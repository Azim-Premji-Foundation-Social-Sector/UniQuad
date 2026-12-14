# Copyright (c) 2026, Azim Premji Foundation and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt, formatdate, getdate

from slcm.slcm.doctype.zoho_journal_settings.zoho_journal_settings import get_application_fee_config

REQUEST_SOURCES = {
	"regular": ("Applicant", "Regular Application Fee"),
	"pace_app": ("PACE Applicant Fee Assignment", "PACE Application Fee"),
	"pace_course": ("PACE Applicant Fee Assignment", "PACE Course Fee"),
	"offer": ("Offer Letter", "Admission Fee"),
	"clat": ("CLAT Admission Candidate", "CLAT University Fee"),
}
# Finance (CLAT - Frappe - Finance requirements): every CLAT University Fee component goes to this
# Zoho ledger (not the students' "… Receivable" ledgers of the Fee Components of the same name)
CLAT_LEDGER = "Fees Received in Advance"


def append_student_fee_rows(rows, warnings, fp_list, is_online, filters, s_date_override=None, ref_override=None):
	"""Append Credit (per Fee Component) and Debit (bank) rows for Fee Payment records."""
	if not fp_list:
		return

	zoho_course_map, prog_map, student_map = _preload_course_resolution(fp_list)
	contacts = _student_contacts({fp.student for fp in fp_list if fp.student})
	demands_map = _fetch_student_demands_map([fp.name for fp in fp_list])
	invoice_comps_map = _fetch_invoice_components_map(fp_list, demands_map)
	comp_ledger = _comp_ledger_map(_collect_student_components(fp_list, demands_map, invoice_comps_map))
	default_bank = get_application_fee_config("regular").bank_account

	for fp in fp_list:
		prog_master, course = _resolve_course(fp, zoho_course_map, prog_map, student_map)
		if filters.get("program") and prog_master != filters.get("program"):
			continue

		s_date = s_date_override if s_date_override else fp.settlement_date
		date_str = formatdate(s_date, "dd-MM-yyyy") if s_date else ""
		utr = ref_override if ref_override else (fp.reference_number or "")
		bank = fp.university_bank_account or filters.get("bank_account") or (
			default_bank if is_online else ("Cash" if fp.payment_mode == "Cash" else "Unknown Bank Account")
		)

		if not course:
			reason = "No Programme found" if not prog_master else f"Programme Master '{prog_master}' has empty zoho_course"
			warnings.append({"reference_number": utr, "student": fp.student, "reason": reason})
			course = ""

		amount = round(flt(fp.amount), 2)
		comp_amounts = _build_student_comp_amounts(fp, amount, demands_map, invoice_comps_map)
		notes = f"online payment settlement on {date_str} for bank account {bank}" if is_online else (fp.remarks or "")
		desc = "online" if is_online else (fp.payment_mode or "")
		batch_id = f"online_{utr or fp.name}_{date_str}" if is_online else f"offline_{utr or fp.name}"

		base = _base_row(date_str, utr, notes, desc, "ACADEMICS - TEACHING", course, fp.student_name, fp.student, batch_id, is_online, s_date)
		base.update(contacts.get(fp.student, {}), payment_reference_number=fp.get("payment_id") or "")
		for c_name, c_amt in comp_amounts.items():
			if abs(c_amt) < 0.01:
				continue
			ledger = comp_ledger.get(c_name, c_name)
			rows.append({**base, "account": ledger, "debit": 0.0, "credit": c_amt, "is_credit": True})

		rows.append({**base, "account": bank, "debit": amount, "credit": 0.0, "is_credit": False})


def fetch_request_sources(kinds, pay_ids=None, offline=False, filters=None):
	"""Fetch paid SLCM Payment Requests for Applicant, PACE (Application & Course Fee), and Offer Letter."""
	if not kinds:
		return []
	filters = filters or {}
	out = []

	for kind in kinds:
		ref_doctype = REQUEST_SOURCES[kind][0]
		conds = ["pr.reference_doctype = %(ref)s", "pr.status = 'Paid'", "pr.docstatus < 2"]
		values = {"ref": ref_doctype}

		if pay_ids is not None:
			if not pay_ids:
				continue
			conds.append("(pr.razorpay_payment_id IN %(ids)s OR pr.transaction_id IN %(ids)s OR pr.gateway_payment_id IN %(ids)s)")
			values["ids"] = tuple(pay_ids)

		if offline:
			conds.append("pr.payment_gateway = 'Manual Payment'")
			for key, op in (("from_date", ">="), ("from_settlement_date", ">="), ("to_date", "<="), ("to_settlement_date", "<=")):
				if filters.get(key):
					conds.append(f"DATE(pr.paid_on) {op} %({key})s")
					values[key] = getdate(filters.get(key))

		if kind in ("pace_app", "pace_course"):
			values["fee_type"] = "Application Fee" if kind == "pace_app" else "Course Fee"

		sql = _request_sql(kind, conds)
		for r in frappe.db.sql(sql, values, as_dict=True):
			r.kind = kind
			out.append(r)

	return out


def append_request_rows(rows, warnings, req_rows, filters, is_online, s_date_override=None, ref_override=None):
	"""Emit Credit (per component/ledger) and Debit (bank) rows for admission and PACE requests."""
	if not req_rows:
		return

	pm_course = {pm.name: pm.zoho_course for pm in frappe.db.get_all("Programme Master", fields=["name", "zoho_course"]) if pm.zoho_course}
	pace_comps = _fetch_pace_components([r.assignment_name for r in req_rows if r.kind == "pace_course" and r.get("assignment_name")])
	offer_comps = _fetch_offer_components([r for r in req_rows if r.kind == "offer"])

	all_comp_names = {"Course Fee"}
	for clist in (*pace_comps.values(), *offer_comps.values()):
		for c_name, _ in clist:
			all_comp_names.add(c_name)
	for r in req_rows:
		if r.kind == "offer" and r.get("fee_type"):
			all_comp_names.add(r.fee_type)
	comp_ledger = _comp_ledger_map(all_comp_names)

	configs = {}
	for ar in req_rows:
		if filters.get("program") and ar.programme != filters.get("program"):
			continue

		cfg_kind = "pace" if ar.kind in ("pace_app", "pace_course") else "regular"
		cfg = configs.get(cfg_kind) or configs.setdefault(cfg_kind, get_application_fee_config(cfg_kind))

		s_date = s_date_override or (getdate(ar.paid_on) if ar.paid_on else None)
		date_str = formatdate(s_date, "dd-MM-yyyy") if s_date else ""
		ref = ref_override if ref_override else (ar.razorpay_payment_id or ar.gateway_payment_id or ar.transaction_id or "")
		if ref == "N/A":
			ref = ""

		course = ar.programme_course or pm_course.get(ar.programme) or pm_course.get(ar.get("programme_title"))
		if not course:
			warnings.append({
				"reference_number": ref,
				"student": ar.applicant,
				"reason": f"{REQUEST_SOURCES[ar.kind][1]}: Programme '{ar.programme or '-'}' has no Zoho Books Course",
			})
			course = ""

		amount = round(flt(ar.amount), 2)
		if amount <= 0:
			continue

		bank = cfg.bank_account
		if ar.kind == "clat" and not is_online:
			# a bank transfer reaches the University account on the CLAT Fee Certificate
			bank = frappe.db.get_single_value("CLAT Admission Settings", "zoho_bank_account") or bank
		notes = f"online payment settlement on {date_str} for bank account {bank}" if is_online else (ar.remarks or f"Application fee received on {date_str}")
		desc = "online" if is_online else (ar.payment_mode or "offline")
		batch_scope = "pace" if cfg_kind == "pace" else "regular_app"
		batch_id = f"online_{ref or ar.name}_{date_str}_{batch_scope}" if is_online else f"offline_{ref}_{ar.name}"

		base = _base_row(date_str, ref, notes, desc, cfg.department, course, ar.applicant_name, ar.applicant, batch_id, is_online, s_date)
		base.update(
			student_email=ar.get("email") or "",
			student_phone=ar.get("phone") or "",
			payment_reference_number=ar.get("payment_id") or "",
		)
		credits = (
			_clat_credits(ar, amount)
			if ar.kind == "clat"
			else _resolve_request_credits(ar, amount, cfg, pace_comps, offer_comps, comp_ledger)
		)
		for account, c_amt in credits:
			if abs(c_amt) < 0.01:
				continue
			rows.append({**base, "account": account, "debit": 0.0, "credit": c_amt, "is_credit": True})

		rows.append({**base, "account": bank, "debit": amount, "credit": 0.0, "is_credit": False})


def _clat_credits(ar, amount):
	"""The CLAT University Fee split as on Finance's Electronic Fee Receipt: the fees paid to CLAT come
	off the Tuition and Facilities Fee; each University Financial Aid waiver off its own component."""
	tuition = (
		flt(ar.tuition_fee)
		- flt(ar.less_counselling_fee)
		- flt(ar.less_confirmation_fee)
		- flt(ar.less_aid_tuition_fee)
	)
	parts = [
		("Admission Fee", ar.admission_fee),
		("Tuition and Facilities Fee", tuition),
		("Housing Fee", flt(ar.housing_fee) - flt(ar.less_aid_housing_fee)),
		("Refundable Deposit", ar.refundable_deposit),
	]
	parts = [(c, flt(v)) for c, v in parts if flt(v) > 0]
	# one line per component (Finance's mapping), all on the same ledger
	return [(CLAT_LEDGER, amt) for _c, amt in _allocate_components(parts, amount).items()]


_CLAT_FIELDS = """
	COALESCE(NULLIF(sm.registration_id, ''), sm.name, c.admit_card_number) AS applicant,
	c.candidate_name AS applicant_name, c.email, c.mobile AS phone,
	prog.program_name AS programme, prog.zoho_course AS programme_course,
	CONCAT('CLAT University Fee, receipt ', IFNULL(c.receipt_number, '')) AS remarks,
	c.admission_fee, c.tuition_fee, c.housing_fee, c.refundable_deposit,
	c.less_counselling_fee, c.less_confirmation_fee, c.less_financial_aid,
	c.less_aid_tuition_fee, c.less_aid_housing_fee
"""
_CLAT_JOINS = """
	LEFT JOIN `tabProgramme` prog ON prog.name = c.programme
	LEFT JOIN `tabStudent Master` sm ON sm.name = c.student
"""


def fetch_clat_offline(filters=None):
	"""CLAT University Fees booked as offline (bank transfer accepted by the office): no Payment Request."""
	filters = filters or {}
	conds = ["c.university_fee_status = 'Paid'", "c.payment_mode = 'Offline'", "c.fee_paid_amount > 0"]
	values = {}
	for key, op in (("from_date", ">="), ("from_settlement_date", ">="), ("to_date", "<="), ("to_settlement_date", "<=")):
		if filters.get(key):
			conds.append(f"DATE(c.fee_paid_on) {op} %({key})s")
			values[key] = getdate(filters.get(key))
	# fixed SQL fragments only; every value is a parameter
	rows = frappe.db.sql(  # nosemgrep: frappe-sql-format-injection
		f"""
		SELECT c.name, c.fee_paid_amount AS amount, c.fee_paid_on AS paid_on, NULL AS razorpay_payment_id,
			NULL AS gateway_payment_id, c.payment_reference AS transaction_id, 'offline' AS payment_mode,
			{_CLAT_FIELDS}
		FROM `tabCLAT Admission Candidate` c
		{_CLAT_JOINS}
		WHERE {" AND ".join(conds)}
		""",
		values,
		as_dict=True,
	)
	for r in rows:
		r.kind = "clat"
	return rows


def _request_sql(kind, conds):
	where = " AND ".join(conds)
	if kind == "clat":
		return f"""
			SELECT pr.name, pr.amount, pr.paid_on, pr.razorpay_payment_id, pr.gateway_payment_id, pr.transaction_id,
				NULL AS payment_mode, {_CLAT_FIELDS}
			FROM `tabSLCM Payment Request` pr
			INNER JOIN `tabCLAT Admission Candidate` c ON c.name = pr.reference_name
			{_CLAT_JOINS}
			WHERE {where}
		"""
	if kind == "regular":
		return f"""
			SELECT pr.name, pr.amount, pr.paid_on, pr.razorpay_payment_id, pr.gateway_payment_id, pr.transaction_id,
				app.name AS applicant, app.candidate_name AS applicant_name,
				app.email AS email, app.mobile_number AS phone,
				prog.program_name AS programme, prog.zoho_course AS programme_course,
				rcpt.payment_mode, rcpt.remarks
			FROM `tabSLCM Payment Request` pr
			INNER JOIN `tabApplicant` app ON app.name = pr.reference_name
			LEFT JOIN `tabProgramme` prog ON prog.name = app.program
			LEFT JOIN `tabApplicant Payment Receipt` rcpt ON rcpt.name = (
				SELECT r.name FROM `tabApplicant Payment Receipt` r
				WHERE r.payment_reference = pr.name AND r.docstatus < 2
				ORDER BY r.creation DESC LIMIT 1)
			WHERE {where}
		"""
	if kind in ("pace_app", "pace_course"):
		return f"""
			SELECT pr.name, pr.amount, pr.paid_on, pr.razorpay_payment_id, pr.gateway_payment_id, pr.transaction_id,
				afa.name AS assignment_name, afa.fee_type, afa.applicant, afa.applicant_name,
				pa.email_address AS email, pa.mobile_number AS phone,
				pp.programme_name AS programme, pp.title AS programme_title, pp.zoho_course AS programme_course,
				NULL AS payment_mode, afa.remarks
			FROM `tabSLCM Payment Request` pr
			INNER JOIN `tabPACE Applicant Fee Assignment` afa ON afa.name = pr.reference_name
			LEFT JOIN `tabPACE Application` pa ON pa.name = afa.applicant
			LEFT JOIN `tabPACE Programme` pp ON pp.name = afa.program
			WHERE {where} AND afa.fee_type = %(fee_type)s
		"""
	return f"""
		SELECT pr.name, pr.amount, pr.paid_on, pr.razorpay_payment_id, pr.gateway_payment_id, pr.transaction_id,
			ol.name AS offer_letter, ol.applicant, app.candidate_name AS applicant_name,
			app.email AS email, app.mobile_number AS phone,
			prog.program_name AS programme, prog.zoho_course AS programme_course,
			rcpt.name AS receipt_name, rcpt.payment_mode, rcpt.remarks,
			COALESCE(rcpt.assignment, afa.name) AS assignment_name,
			COALESCE(rcpt.fee_type, afa.fee_type, 'Admission Fee') AS fee_type
		FROM `tabSLCM Payment Request` pr
		INNER JOIN `tabOffer Letter` ol ON ol.name = pr.reference_name
		INNER JOIN `tabApplicant` app ON app.name = ol.applicant
		LEFT JOIN `tabProgramme` prog ON prog.name = COALESCE(NULLIF(ol.program, ''), app.program)
		LEFT JOIN `tabApplicant Payment Receipt` rcpt ON rcpt.name = (
			SELECT r.name FROM `tabApplicant Payment Receipt` r
			WHERE r.payment_reference = pr.name AND r.docstatus < 2
			ORDER BY r.creation DESC LIMIT 1)
		LEFT JOIN `tabApplicant Fee Assignment` afa ON afa.name = (
			SELECT a.name FROM `tabApplicant Fee Assignment` a
			WHERE a.offer_letter = ol.name AND a.docstatus < 2 AND a.creation <= pr.creation
			ORDER BY a.creation DESC LIMIT 1)
		WHERE {where}
	"""


def _resolve_request_credits(ar, amount, cfg, pace_comps, offer_comps, comp_ledger):
	if ar.kind in ("regular", "pace_app"):
		return [(cfg.ledger, amount)]

	if ar.kind == "pace_course":
		comp_rows = pace_comps.get(ar.get("assignment_name"), [])
		if not comp_rows:
			return [(comp_ledger.get("Course Fee", "PACE Course Fee"), amount)]
		return [(comp_ledger.get(c, c), amt) for c, amt in _allocate_components(comp_rows, amount).items()]

	comp_rows = offer_comps.get(ar.name, [])
	if not comp_rows:
		ft = ar.get("fee_type") or "Admission Fee"
		return [(comp_ledger.get(ft, ft), amount)]
	return [(comp_ledger.get(c, c), amt) for c, amt in _allocate_components(comp_rows, amount, scale=True).items()]


def _allocate_components(comp_rows, target_amount, scale=False):
	raw_total = round(sum(flt(amt) for _, amt in comp_rows), 2)
	if raw_total <= 0:
		return {"Unallocated Fee": target_amount}

	out = {}
	if scale or raw_total > target_amount + 0.01:
		allocated = 0.0
		for idx, (c_name, amt) in enumerate(comp_rows):
			if idx == len(comp_rows) - 1:
				share = round(target_amount - allocated, 2)
			else:
				share = round(flt(amt) * target_amount / raw_total, 2)
				allocated = round(allocated + share, 2)
			out[c_name] = round(out.get(c_name, 0.0) + share, 2)
		return out

	for c_name, amt in comp_rows:
		out[c_name] = round(out.get(c_name, 0.0) + flt(amt), 2)
	rem = round(target_amount - raw_total, 2)
	if abs(rem) >= 0.01:
		out["Unallocated Fee"] = round(out.get("Unallocated Fee", 0.0) + rem, 2)
	return out


def _fetch_pace_components(assignment_names):
	if not assignment_names:
		return {}
	rows = frappe.db.sql(
		"""
		SELECT parent, fee_component, COALESCE(NULLIF(total_amount, 0), amount) AS amt
		FROM `tabPACE Fee Component`
		WHERE parent IN %s AND parenttype = 'PACE Applicant Fee Assignment'
		ORDER BY idx ASC
		""",
		(tuple(assignment_names),),
		as_dict=True,
	)
	out = {}
	for r in rows:
		if r.fee_component and flt(r.amt) > 0:
			out.setdefault(r.parent, []).append((r.fee_component, flt(r.amt)))
	return out


def _fetch_offer_components(offer_reqs):
	receipt_names = [r.receipt_name for r in offer_reqs if r.get("receipt_name")]
	assign_names = [r.assignment_name for r in offer_reqs if r.get("assignment_name")]

	rcpt_map = {}
	if receipt_names:
		for r in frappe.db.sql(
			"""
			SELECT parent, fee_component, COALESCE(NULLIF(total_amount, 0), amount) AS amt
			FROM `tabApplicant Receipt Component`
			WHERE parent IN %s AND parenttype = 'Applicant Payment Receipt'
			ORDER BY idx ASC
			""",
			(tuple(receipt_names),),
			as_dict=True,
		):
			if r.fee_component and flt(r.amt) > 0:
				rcpt_map.setdefault(r.parent, []).append((r.fee_component, flt(r.amt)))

	afa_map = {}
	if assign_names:
		for r in frappe.db.sql(
			"""
			SELECT parent, fee_component, COALESCE(NULLIF(total_amount, 0), amount) AS amt
			FROM `tabApplicant Fee Component Child`
			WHERE parent IN %s AND parenttype = 'Applicant Fee Assignment'
			ORDER BY idx ASC
			""",
			(tuple(assign_names),),
			as_dict=True,
		):
			if r.fee_component and flt(r.amt) > 0:
				afa_map.setdefault(r.parent, []).append((r.fee_component, flt(r.amt)))

	out = {}
	for req in offer_reqs:
		comps = rcpt_map.get(req.get("receipt_name")) or afa_map.get(req.get("assignment_name")) or []
		if comps:
			out[req.name] = comps
	return out


def _preload_course_resolution(fp_list):
	pm_list = frappe.db.get_all("Programme Master", fields=["name", "zoho_course"])
	zoho_course_map = {pm.name: pm.zoho_course for pm in pm_list if pm.zoho_course}

	prog_names = {fp.program for fp in fp_list if fp.program}
	student_names = {fp.student for fp in fp_list if fp.student}

	prog_map = {}
	prog_course_map = {}
	if prog_names:
		progs = frappe.db.get_all("Programme", filters={"name": ("in", list(prog_names))}, fields=["name", "program_name", "zoho_course"])
		prog_map = {p.name: p.program_name for p in progs if p.program_name}
		prog_course_map = {p.program_name: p.zoho_course for p in progs if p.program_name and p.zoho_course}

	student_map = {}
	if student_names:
		students = frappe.db.get_all("Student Master", filters={"name": ("in", list(student_names))}, fields=["name", "programme_of_study"])
		pos_ids = {s.programme_of_study for s in students if s.programme_of_study}
		pos_map = {}
		if pos_ids:
			for p in frappe.db.get_all("Programme", filters={"name": ("in", list(pos_ids))}, fields=["name", "program_name", "zoho_course"]):
				pos_map[p.name] = p
		for s in students:
			pos = pos_map.get(s.programme_of_study)
			pos_prog_name = pos.program_name if pos else None
			if pos and pos.program_name and pos.zoho_course:
				prog_course_map[pos.program_name] = pos.zoho_course
			student_map[s.name] = {"master_programme": pos_prog_name, "pos_prog_name": pos_prog_name}

	return {**zoho_course_map, **prog_course_map}, prog_map, student_map


def _resolve_course(fp, zoho_course_map, prog_map, student_map):
	prog_master = prog_map.get(fp.program) if fp.program else None
	s_info = student_map.get(fp.student, {})
	prog_master = prog_master or s_info.get("master_programme") or s_info.get("pos_prog_name")
	zoho_course = zoho_course_map.get(prog_master) if prog_master else None
	return prog_master, zoho_course


def _student_contacts(student_names):
	"""Email and phone per Student Master, for the student-level export."""
	if not student_names:
		return {}
	rows = frappe.db.get_all(
		"Student Master",
		filters={"name": ("in", list(student_names))},
		fields=["name", "email", "official_email_id", "personal_email", "phone"],
	)
	return {
		s.name: {
			"student_email": s.email or s.official_email_id or s.personal_email or "",
			"student_phone": s.phone or "",
		}
		for s in rows
	}


def _fetch_student_demands_map(fp_names):
	rows = frappe.db.sql(
		"""
		SELECT fpdr.parent, fpdr.amount_allocated, fd.fee_component
		FROM `tabFee Payment Demand Row` fpdr
		LEFT JOIN `tabFee Demand` fd ON fd.name = fpdr.fee_demand
		WHERE fpdr.parent IN %s
		""",
		(tuple(fp_names),),
		as_dict=True,
	)
	out = {}
	for r in rows:
		out.setdefault(r.parent, []).append(r)
	return out


def _fetch_invoice_components_map(fp_list, demands_map):
	inv_names = {fp.fee_invoice for fp in fp_list if fp.get("fee_invoice") and not demands_map.get(fp.name)}
	if not inv_names:
		return {}
	rows = frappe.db.sql(
		"""
		SELECT parent, fee_component, COALESCE(NULLIF(total_amount, 0), amount) AS amt
		FROM `tabFee Component Child`
		WHERE parent IN %s AND parenttype = 'Fee Invoice'
		ORDER BY idx ASC
		""",
		(tuple(inv_names),),
		as_dict=True,
	)
	out = {}
	for r in rows:
		if r.fee_component and flt(r.amt) > 0:
			out.setdefault(r.parent, []).append((r.fee_component, flt(r.amt)))
	return out


def _collect_student_components(fp_list, demands_map, invoice_comps_map):
	names = {r.fee_component for rows in demands_map.values() for r in rows if r.fee_component}
	names.update(c for comps in invoice_comps_map.values() for c, _ in comps)
	names.update(fp.fee_component for fp in fp_list if fp.get("fee_component"))
	return names


def _build_student_comp_amounts(fp, amount, demands_map, invoice_comps_map):
	d_rows = demands_map.get(fp.name, [])
	if d_rows:
		comp_rows = [(dr.fee_component or "Unallocated Fee", flt(dr.amount_allocated)) for dr in d_rows]
		if sum(a for _, a in comp_rows) > amount + 0.01:
			# Amount is net of gateway charges: spread the shortfall across components.
			return _allocate_components(comp_rows, amount, scale=True)
		comp_amounts = {}
		for c, amt in comp_rows:
			comp_amounts[c] = comp_amounts.get(c, 0.0) + amt
		rem = round(amount - round(sum(comp_amounts.values()), 2), 2)
		if abs(rem) >= 0.01:
			comp_amounts["Unallocated Fee"] = comp_amounts.get("Unallocated Fee", 0.0) + rem
		return comp_amounts

	inv_comps = invoice_comps_map.get(fp.get("fee_invoice"), [])
	if inv_comps:
		return _allocate_components(inv_comps, amount, scale=True)

	if fp.get("fee_component"):
		return {fp.fee_component: amount}

	return {"Unallocated Fee": amount}


def _comp_ledger_map(comp_names):
	names = [c for c in comp_names if c]
	if not names:
		return {}
	rows = frappe.db.get_all("Fee Component", filters={"name": ["in", names]}, fields=["name", "ledger"])
	return {c.name: c.ledger for c in rows if c.ledger}


def _base_row(date_str, ref, notes, desc, dept, course, student_name, student_id, batch_id, is_online, raw_date):
	return {
		"journal_date": date_str,
		"settlement_date": date_str,
		"reference_number": ref,
		"payment_reference_number": "",
		"journal_number_prefix": "JN-Frappe-",
		"journal_number_suffix": "",
		"notes": notes,
		"journal_type": "Both",
		"currency": "INR",
		"description": desc,
		"contact_name": "Frappe",
		"department": dept,
		"course": course,
		"student_name": student_name,
		"student_id": student_id,
		"student_email": "",
		"student_phone": "",
		"batch_id": batch_id,
		"is_online": is_online,
		"raw_date": raw_date,
		"ref_sort": ref,
	}
