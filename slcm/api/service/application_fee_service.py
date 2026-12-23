# Copyright (c) 2026, TFSS and contributors
# Application fee payment service - integrates with Payment Request and Applicant Fee Assignment

import frappe
from frappe import _
from frappe.utils import cint, flt


def get_programme_application_fee_name(admission_cycle, program=None, campus=None):
	"""
	Name of the Application Fee mapped to a programme in Admission Cycle > Programmes.

	Lookup order:
	1. Row matching cycle + programme + campus
	2. Any row for cycle + programme that has a fee (applicant campus not set / not matched)
	3. When no programme is given: the fee shared by every programme row in the cycle (only if unambiguous)
	"""
	if not admission_cycle:
		return None

	base = {"parent": admission_cycle, "parenttype": "Admission Cycle", "parentfield": "programs",
		"application_fee": ["is", "set"]}

	if program:
		if campus:
			name = frappe.db.get_value(
				"Admission Cycle Program", {**base, "program": program, "campus": campus}, "application_fee"
			)
			if name:
				return name
		return frappe.db.get_value(
			"Admission Cycle Program", {**base, "program": program}, "application_fee", order_by="idx asc"
		)

	fees = {
		r.application_fee
		for r in frappe.get_all("Admission Cycle Program", filters=base, fields=["application_fee"])
	}
	return fees.pop() if len(fees) == 1 else None


def get_application_fee_doc(admission_cycle, program=None, campus=None):
	"""
	Resolves the Application Fee document for an applicant's programme:
	1. Application Fee set on the programme row of the Admission Cycle (see get_programme_application_fee_name)
	2. Fall back to the cycle's academic_year Application Fee, only if that year has just one
	Returns None (and logs) when nothing is configured or the linked record is missing.
	"""
	if not admission_cycle:
		return None

	app_fee_name = get_programme_application_fee_name(admission_cycle, program, campus)
	if not app_fee_name:
		# Fallback only when the Academic Year has exactly one Application Fee; with several,
		# guessing could charge the wrong fee, so treat it as not configured.
		academic_year = frappe.db.get_value("Admission Cycle", admission_cycle, "academic_year")
		if academic_year:
			year_fees = frappe.get_all(
				"Application Fee", filters={"academic_year": academic_year}, pluck="name", limit=2
			)
			if len(year_fees) == 1:
				app_fee_name = year_fees[0]

	if not app_fee_name:
		return None

	try:
		return frappe.get_cached_doc("Application Fee", app_fee_name)
	except frappe.DoesNotExistError:
		frappe.log_error(
			title="Application Fee not found",
			message=f"Application Fee '{app_fee_name}' (cycle '{admission_cycle}', programme '{program}', "
			f"campus '{campus}') does not exist.",
		)
		return None


def _resolve_applicant(applicant):
	if isinstance(applicant, str):
		try:
			return frappe.get_doc("Applicant", applicant)
		except frappe.DoesNotExistError:
			return None
	return applicant


def get_application_fee_for_category(
	program=None,
	admission_cycle=None,
	category=None,
	is_foreign=False,
	applicant=None,
	gender=None,
	pwd=None,
	campus=None,
):
	"""
	Returns application fee amount from the Application Fee mapped to the applicant's programme
	in Admission Cycle > Programmes.

	Priority:
	1. International candidate (only foriegn_national == "Yes"):
	   returns international_application_fee.
	2. Domestic candidate:
	   a. Women: if gender == "Female" and 'Women' is configured in Application Fee
	   b. PWD: if pwd == "Yes" and 'PWD' is configured in Application Fee
	   c. Vertical Category: if category (SC, ST, OBC-NCL, EWS) is configured
	   d. Fallback to General / Unreserved
	   e. 0 if no match
	"""
	applicant = _resolve_applicant(applicant)

	if applicant:
		if not admission_cycle:
			admission_cycle = applicant.admission_cycle
		if not program:
			program = applicant.program
		if not campus:
			campus = getattr(applicant, "campus", None)
		is_foreign = (getattr(applicant, "foriegn_national", "") or "").strip() == "Yes"
		if gender is None:
			gender = getattr(applicant, "gender", None)
		if pwd is None:
			pwd = getattr(applicant, "pwd", None)
		if not category:
			category = getattr(applicant, "whether_scstobc_ncl", None)

	if not admission_cycle:
		return 0

	app_fee = get_application_fee_doc(admission_cycle, program, campus)
	if not app_fee:
		return 0

	# 1. International
	if is_foreign:
		return flt(getattr(app_fee, "international_application_fee", 0), 2)

	# 2. Domestic
	fee_map = {}
	for row in getattr(app_fee, "application_fee_by_category", []):
		cname = (getattr(row, "admission_category", "") or "").strip().lower()
		if cname:
			fee_map[cname] = flt(row.application_fee, 2)

	# a. Women
	if (gender or "").strip().lower() == "female":
		if "women" in fee_map:
			return fee_map["women"]

	# b. PWD
	if (pwd or "").strip().lower() == "yes":
		if "pwd" in fee_map:
			return fee_map["pwd"]

	# c. Vertical Category
	if category:
		cat_key = category.strip().lower()
		if cat_key in fee_map:
			return fee_map[cat_key]

	# d. General
	for gen_key in ("general", "gen", "unreserved"):
		if gen_key in fee_map:
			return fee_map[gen_key]

	return 0


def is_application_fee_configured(
	admission_cycle, category=None, is_foreign=False, gender=None, pwd=None, program=None, campus=None
):
	"""True when the programme's Application Fee defines a fee for this candidate — including an explicit 0.
	False when get_application_fee_for_category returned 0 only because nothing matched
	(no Application Fee for the programme/cycle, or no category / General row)."""
	app_fee = get_application_fee_doc(admission_cycle, program, campus) if admission_cycle else None
	if not app_fee:
		return False
	if is_foreign:
		return app_fee.get("international_application_fee") is not None
	keys = {(getattr(r, "admission_category", "") or "").strip().lower()
		for r in getattr(app_fee, "application_fee_by_category", [])}
	if (gender or "").strip().lower() == "female" and "women" in keys:
		return True
	if (pwd or "").strip().lower() == "yes" and "pwd" in keys:
		return True
	if category and category.strip().lower() in keys:
		return True
	return bool(keys & {"general", "gen", "unreserved"})


def get_payment_gateway_for_application_fee(program=None, admission_cycle=None, campus=None):
	"""
	Returns Payment Gateway from the Application Fee mapped to the programme in the admission cycle.
	"""
	if not admission_cycle:
		return None

	app_fee = get_application_fee_doc(admission_cycle, program, campus)
	if app_fee and getattr(app_fee, "payment_gateway", None):
		return app_fee.payment_gateway
	return None


def get_payment_receipt_template_for_policy(program=None, admission_cycle=None, campus=None):
	"""
	Returns Payment Receipt Template (Print Format) from the programme's Application Fee document.
	"""
	if not admission_cycle:
		return None

	app_fee = get_application_fee_doc(admission_cycle, program, campus)
	if app_fee and getattr(app_fee, "payment_receipt_template", None):
		return app_fee.payment_receipt_template
	return None


def get_or_create_application_fee_component():
	"""Ensure Fee Component 'Application Fee' exists for Applicant Fee Component child rows."""
	if frappe.db.exists("Fee Component", "Application Fee"):
		return "Application Fee"
	comp = frappe.new_doc("Fee Component")
	comp.component_name = "Application Fee"
	comp.component_type = "Other"
	comp.demand_type = "Non Academic"
	comp.amount = 0
	comp.insert(ignore_permissions=True)
	return comp.name


def _application_fee_component_row(fee_component_name, amount):
	amt = flt(amount, 2)
	return {
		"fee_component": fee_component_name,
		"component_name": "Application Fee",
		"amount": amt,
		"is_taxable": 0,
		"tax_rate": 0,
		"tax_amount": 0,
		"total_amount": amt,
	}


def _scholarship_benefit_for_applicant(applicant_name, admission_cycle):
	"""Approved scholarship total for applicant + cycle (same rule as AFA.apply_scholarship)."""
	if not applicant_name or not admission_cycle:
		return 0
	total_benefit = frappe.db.sql(
		"""
		SELECT SUM(calculated_benefit)
		FROM `tabScholarship Application`
		WHERE applicant_id = %s
		AND admission_cycle = %s
		AND status = 'Approved'
		""",
		(applicant_name, admission_cycle),
	)[0][0]
	return flt(total_benefit or 0)


def get_application_fee_paid_amount(applicant_name):
	"""Amount the applicant has paid and kept: Application Fee receipts minus processed overpayment refunds."""
	if not applicant_name:
		return 0.0
	return flt(get_application_fee_received_amount(applicant_name) - get_application_fee_refunded_amount(applicant_name), 2)


def get_application_fee_refunded_amount(applicant_name):
	"""Overpayment refunds that have left the account (status Processed)."""
	if not applicant_name:
		return 0.0
	from frappe.query_builder.functions import Sum

	rr = frappe.qb.DocType("Refund Request")
	row = (
		frappe.qb.from_(rr)
		.select(Sum(rr.refund_amount))
		.where((rr.applicant == applicant_name) & (rr.is_overpayment_refund == 1) & (rr.status == "Processed"))
	).run()
	return flt(row[0][0] if row else 0, 2)


def get_application_fee_refunds(applicant_name):
	"""Overpayment Refund Requests the applicant may see (newest first)."""
	if not applicant_name:
		return []
	return frappe.get_all(
		"Refund Request",
		filters={
			"applicant": applicant_name,
			"is_overpayment_refund": 1,
			"status": ["not in", ["Rejected", "Draft"]],
		},
		fields=["name", "status", "refund_amount", "refund_date", "applicant_payment_receipt"],
		order_by="creation desc",
	)


def get_application_fee_received_amount(applicant_name):
	"""Total net amount collected across non-cancelled Application Fee receipts."""
	if not applicant_name:
		return 0.0
	row = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(COALESCE(NULLIF(net_amount, 0), total_amount, 0)), 0)
		FROM `tabApplicant Payment Receipt`
		WHERE applicant = %s
		  AND docstatus < 2
		  AND IFNULL(offer_letter, '') = ''
		  AND IFNULL(fee_type, 'Application Fee') = 'Application Fee'
		""",
		applicant_name,
	)
	return flt(row[0][0] if row else 0, 2)


def get_application_fee_receipts(applicant_name):
	"""All active Application Fee receipts for an applicant (oldest first)."""
	if not applicant_name:
		return []
	return frappe.db.sql(
		"""
		SELECT name, payment_date, payment_mode, transaction_id, net_amount, total_amount
		FROM `tabApplicant Payment Receipt`
		WHERE applicant = %s
		  AND docstatus < 2
		  AND IFNULL(offer_letter, '') = ''
		  AND IFNULL(fee_type, 'Application Fee') = 'Application Fee'
		ORDER BY creation ASC
		""",
		applicant_name,
		as_dict=True,
	)


def _write_afa_application_fee_grid(doc, fee_component_name, fee_amount, sch, applicant, paid_amount=0.0):
	"""Replace fee_components with one Application Fee line; set scholarship + paid amount; recalc totals."""
	doc.fee_components = []
	doc.append(
		"fee_components",
		_application_fee_component_row(fee_component_name, fee_amount),
	)
	doc.scholarship_amount = sch
	doc.scholarship_applied = 1 if sch > 0 else 0
	doc.paid_amount = flt(paid_amount, 2)
	doc.program = applicant.program
	doc.admission_cycle = applicant.admission_cycle
	doc.academic_year = applicant.academic_year
	doc.calculate_totals()


def sync_application_fee_assignment_for_applicant(applicant_name):
	"""
	Create or update Applicant Fee Assignment for Application Fee.

	- Amount is stored in ``fee_components``.
	- Tracks ``paid_amount`` and ``outstanding_amount`` from Application Fee receipts so
	  category/fee revisions preserve prior payments and surface any balance due.
	"""
	applicant_name = (applicant_name or "").strip()
	if not applicant_name or not frappe.db.exists("Applicant", applicant_name):
		return None

	applicant = frappe.get_doc("Applicant", applicant_name)
	if not applicant.program or not applicant.admission_cycle:
		return None

	is_foreign = (applicant.foriegn_national or "").strip() == "Yes"
	fee_amount = flt(
		get_application_fee_for_category(
			program=applicant.program,
			admission_cycle=applicant.admission_cycle,
			category=applicant.whether_scstobc_ncl,
			is_foreign=is_foreign,
			applicant=applicant,
		),
		2,
	)

	fee_status = (applicant.application_fee_status or "").strip()
	receipt_paid = get_application_fee_paid_amount(applicant_name)
	# Preserve legacy Paid applicants that predate receipt records or had manual Paid set.
	stored_paid = flt(applicant.get("application_fee_paid") or 0, 2)
	paid_amount = receipt_paid if receipt_paid > 0 else stored_paid
	if fee_status == "Paid" and paid_amount <= 0 and flt(applicant.application_fee_amount or 0) > 0:
		paid_amount = flt(applicant.application_fee_amount, 2)

	balance = max(0.0, flt(fee_amount - paid_amount, 2))
	excess = max(0.0, flt(paid_amount - fee_amount, 2)) if fee_amount > 0 else 0.0
	if fee_status == "Waived":
		balance = 0.0
		excess = 0.0

	updates = {}
	if fee_amount > 0 and flt(applicant.application_fee_amount or 0) != fee_amount:
		updates["application_fee_amount"] = fee_amount
	if flt(applicant.get("application_fee_paid") or 0) != paid_amount:
		updates["application_fee_paid"] = paid_amount
	if flt(applicant.get("application_fee_balance") or 0) != balance:
		updates["application_fee_balance"] = balance
	if flt(applicant.get("application_fee_excess") or 0) != excess:
		updates["application_fee_excess"] = excess
	refunded = get_application_fee_refunded_amount(applicant_name)
	if flt(applicant.get("application_fee_refunded") or 0) != refunded:
		updates["application_fee_refunded"] = refunded

	if fee_status != "Waived":
		if paid_amount > 0 and balance > 0:
			target_app_status = "Partially Paid"
		elif paid_amount > 0 and balance <= 0:
			target_app_status = "Paid"
		else:
			target_app_status = fee_status or "Pending"
		if target_app_status != fee_status:
			updates["application_fee_status"] = target_app_status
			fee_status = target_app_status

	if updates:
		frappe.db.set_value("Applicant", applicant_name, updates)

	if fee_amount <= 0 and fee_status not in ("Paid", "Waived"):
		return None

	if fee_status in ("Paid", "Waived") and balance <= 0:
		target_status = "Paid"
	elif paid_amount > 0 and balance > 0:
		target_status = "Partially Paid"
	else:
		target_status = "Assigned"

	sch = _scholarship_benefit_for_applicant(applicant_name, applicant.admission_cycle)

	fee_component_name = get_or_create_application_fee_component()

	existing = frappe.db.get_value(
		"Applicant Fee Assignment",
		{"applicant": applicant_name, "fee_type": "Application Fee", "status": ["!=", "Cancelled"]},
		"name",
	)

	def _finalize_status(doc_obj):
		updates = {
			"total_amount": doc_obj.total_amount,
			"final_payable_amount": doc_obj.final_payable_amount,
			"paid_amount": doc_obj.paid_amount,
			"outstanding_amount": doc_obj.outstanding_amount,
		}
		if target_status in ("Paid", "Partially Paid", "Assigned"):
			updates["status"] = target_status
		frappe.db.set_value("Applicant Fee Assignment", doc_obj.name, updates, update_modified=True)

	if existing:
		doc = frappe.get_doc("Applicant Fee Assignment", existing)
		if doc.docstatus == 2:
			return doc.name
		doc.flags.ignore_permissions = True
		doc.flags.skip_auto_receipt = True
		_write_afa_application_fee_grid(doc, fee_component_name, fee_amount, sch, applicant, paid_amount=paid_amount)
		# AFA is often submitted; programme/cycle/totals must follow Applicant.
		if cint(doc.docstatus) == 1:
			doc.flags.ignore_validate_update_after_submit = True
		doc.save()
		if doc.docstatus == 0:
			doc.reload()
			doc.submit()
		_finalize_status(doc)
		return doc.name

	assignment = frappe.new_doc("Applicant Fee Assignment")
	assignment.applicant = applicant_name
	assignment.fee_type = "Application Fee"
	assignment.offer_letter = None
	assignment.program = applicant.program
	assignment.admission_cycle = applicant.admission_cycle
	assignment.academic_year = applicant.academic_year
	assignment.assignment_date = frappe.utils.today()
	assignment.flags.ignore_permissions = True
	assignment.flags.skip_auto_receipt = True
	_write_afa_application_fee_grid(assignment, fee_component_name, fee_amount, sch, applicant, paid_amount=paid_amount)
	assignment.insert()
	assignment.submit()
	_finalize_status(assignment)
	return assignment.name


def get_paid_application_fee_payment_request(applicant_name):
	"""Latest submitted SLCM Payment Request with status Paid for the applicant's application fee."""
	return frappe.db.get_value(
		"SLCM Payment Request",
		{"reference_doctype": "Applicant", "reference_name": applicant_name, "docstatus": 1, "status": "Paid"},
		"name",
		order_by="modified desc",
	)


def get_application_fee_payment_problems(applicant_name):
	"""Why the application fee payment is not fully recorded.

	Empty when the Applicant fee status, a submitted SLCM Payment Request and the submitted
	Application Fee Assignment all show Paid.
	"""
	problems = []
	fee_status = frappe.db.get_value("Applicant", applicant_name, "application_fee_status")
	if (fee_status or "").strip() != "Paid":
		problems.append(_("Applicant application fee status is {0}, not Paid.").format(fee_status or _("empty")))
	if not get_paid_application_fee_payment_request(applicant_name):
		problems.append(_("No submitted SLCM Payment Request with status Paid."))
	if not frappe.db.exists(
		"Applicant Fee Assignment",
		{"applicant": applicant_name, "fee_type": "Application Fee", "docstatus": 1, "status": "Paid"},
	):
		problems.append(_("No submitted Application Fee Assignment with status Paid."))
	return problems


def repair_application_fee_records(applicant_name):
	"""Bring the Applicant fee status, receipt and Fee Assignment in line with a Paid Payment Request.

	The Payment Request is the proof that money was received, so it is never changed here.
	Does nothing when there is no Paid Payment Request.
	"""
	pr_name = get_paid_application_fee_payment_request(applicant_name)
	if not pr_name:
		return

	from slcm.api.service.fee_service import FeeService

	pr = frappe.db.get_value(
		"SLCM Payment Request", pr_name, ["razorpay_payment_id", "transaction_id", "amount"], as_dict=True
	)
	FeeService._generate_application_fee_receipt(
		frappe.get_doc("Applicant", applicant_name),
		pr.razorpay_payment_id or pr.transaction_id or pr_name,
		"Online",
		amount_override=flt(pr.amount or 0) or None,
	)
	sync_application_fee_assignment_for_applicant(applicant_name)
	applicant_row = frappe.db.get_value(
		"Applicant", applicant_name, ["application_fee_status", "application_fee_balance"], as_dict=True
	) or {}
	if (applicant_row.get("application_fee_status") or "").strip() != "Paid" and flt(applicant_row.get("application_fee_balance")) <= 0:
		frappe.db.set_value("Applicant", applicant_name, "application_fee_status", "Paid")
		sync_application_fee_assignment_for_applicant(applicant_name)


@frappe.whitelist(methods=["POST"])
def desk_resync_application_fee_assignment(afa_name):
	"""Desk: rebuild Application Fee grid from Applicant + policy; then commit."""
	afa_name = (afa_name or "").strip()
	if not afa_name:
		frappe.throw(_("Applicant Fee Assignment is required."))
	doc = frappe.get_doc("Applicant Fee Assignment", afa_name)
	if doc.fee_type != "Application Fee":
		frappe.throw(_("Only Application Fee assignments can be synced here."))
	if not doc.applicant:
		frappe.throw(_("Applicant is not set."))
	doc.check_permission("write")
	sync_application_fee_assignment_for_applicant(doc.applicant)
	frappe.db.commit()
	return {"ok": 1, "name": doc.applicant}


def create_application_fee_assignment(applicant_name):
	"""Backward-compatible alias for payment/order flows."""
	return sync_application_fee_assignment_for_applicant(applicant_name)


def _get_applicant_category(applicant_name):
	"""
	Get reservation category for fee calculation & assignment.
	Order of preference:
	1. International (if foriegn_national == "Yes")
	2. Women (if gender == "Female" and configured in Application Fee)
	3. PWD (if pwd == "Yes" and configured in Application Fee)
	4. Specific reserved vertical categories (SC/ST/OBC-NCL/EWS)
	5. General / Unreserved
	"""
	if not applicant_name or not frappe.db.exists("Applicant", applicant_name):
		return None

	app_data = frappe.db.get_value(
		"Applicant",
		applicant_name,
		["admission_cycle", "program", "campus", "foriegn_national", "gender", "pwd", "whether_scstobc_ncl"],
		as_dict=True,
	)
	if not app_data:
		return None

	if (app_data.foriegn_national or "").strip() == "Yes":
		return "International"

	app_fee = get_application_fee_doc(app_data.admission_cycle, app_data.program, app_data.campus)
	configured_categories = set()
	if app_fee:
		for row in getattr(app_fee, "application_fee_by_category", []):
			if row.admission_category:
				configured_categories.add(row.admission_category.strip().lower())

	# 1. Women
	if (app_data.gender or "").strip().lower() == "female" and "women" in configured_categories:
		return "Women"

	# 2. PWD
	if (app_data.pwd or "").strip().lower() == "yes" and "pwd" in configured_categories:
		return "PWD"

	# 3. Vertical category from whether_scstobc_ncl
	vert = (app_data.whether_scstobc_ncl or "").strip()
	if vert and vert.lower() in configured_categories:
		return vert

	# 4. Vertical category from Applicant Category child table
	rows = frappe.get_all(
		"Applicant Category",
		filters={"parent": applicant_name, "parenttype": "Applicant"},
		fields=["category"],
		order_by="idx asc",
	)
	if rows:
		for row in rows:
			name = (row.category or "").strip()
			if name and name.lower() not in ("general", "gen", "unreserved"):
				return name

	if vert and vert.upper() in {"SC", "ST", "OBC-NCL", "EWS"}:
		return vert

	if rows:
		return (rows[0].category or "").strip() or "General"

	return vert or "General"


@frappe.whitelist()
def get_application_fee_details(applicant_name):
	"""
	Returns application fee amount, paid/balance breakdown, currency, and status for the given Applicant.
	Used by the portal UI to show fee (or remaining differential balance) and enable/disable pay button.
	"""
	from slcm.security.access import assert_owns_applicant
	assert_owns_applicant(applicant_name)
	applicant = frappe.get_doc("Applicant", applicant_name)
	category = _get_applicant_category(applicant_name)
	is_foreign = (applicant.foriegn_national or "").strip() == "Yes"

	total_fee = flt(
		get_application_fee_for_category(
			program=applicant.program,
			admission_cycle=applicant.admission_cycle,
			category=applicant.whether_scstobc_ncl,
			is_foreign=is_foreign,
			applicant=applicant,
		),
		2,
	)

	if total_fee != flt(applicant.application_fee_amount):
		frappe.db.set_value("Applicant", applicant_name, "application_fee_amount", total_fee)
		frappe.db.commit()

	try:
		sync_application_fee_assignment_for_applicant(applicant_name)
		frappe.db.commit()
	except Exception:
		frappe.log_error(
			frappe.get_traceback(),
			"get_application_fee_details — sync_application_fee_assignment_for_applicant",
		)

	applicant.reload()
	status = (applicant.application_fee_status or "Pending").strip()
	paid_amount = flt(applicant.get("application_fee_paid") or 0, 2)
	balance_amount = flt(applicant.get("application_fee_balance") or 0, 2)
	if status == "Waived":
		balance_amount = 0.0
	elif paid_amount <= 0 and status != "Paid":
		balance_amount = total_fee

	is_partial = paid_amount > 0 and balance_amount > 0
	payable_now = balance_amount if is_partial else total_fee

	app_fee = get_application_fee_doc(applicant.admission_cycle, applicant.program, applicant.campus)
	payment_gateway = getattr(app_fee, "payment_gateway", None) if app_fee else None
	currency = getattr(app_fee, "currency", None) or "INR"
	receipts = get_application_fee_receipts(applicant_name)

	return {
		"applicant_name": applicant_name,
		"fee_amount": payable_now,
		"total_fee_amount": total_fee,
		"paid_amount": paid_amount,
		"balance_amount": balance_amount,
		"is_partial": is_partial,
		"currency": currency,
		"application_fee_status": status,
		"reservation_category": category,
		"program": applicant.program,
		"can_submit": (status in ("Paid", "Waived")) and balance_amount <= 0,
		"online_payment_enabled": True,
		"payment_gateway": payment_gateway,
		"receipts": receipts,
		"excess_amount": flt(applicant.get("application_fee_excess") or 0, 2),
		"refunded_amount": flt(applicant.get("application_fee_refunded") or 0, 2),
		"refunds": get_application_fee_refunds(applicant_name),
		# Shown on the portal fee card so the candidate can check the details before paying
		"review": {
			"candidate_name": applicant.get("candidate_name") or "",
			"email": applicant.get("email") or "",
			"program": (
				frappe.db.get_value("Programme", applicant.program, "program_name") or applicant.program or ""
			)
			if applicant.program
			else "",
			"applicant_type": "International" if is_foreign else "Domestic",
			"category": applicant.get("whether_scstobc_ncl") or "",
			"nationality": applicant.get("nationality") or "",
			"status": applicant.get("status") or "",
		},
	}


@frappe.whitelist(methods=["POST"])
def change_applicant_category_and_recalculate(
	applicant_name,
	new_category,
	reason,
	caste_certificate=None,
	reevaluate_eligibility=0,
):
	"""Desk-only: update Applicant category, recalculate fee & balance due, and log audit trail."""
	from slcm.security.access import require_desk_user

	require_desk_user()
	applicant_name = (applicant_name or "").strip()
	new_category = (new_category or "").strip()
	reason = (reason or "").strip()

	if not applicant_name or not frappe.db.exists("Applicant", applicant_name):
		frappe.throw(_("Applicant {0} not found.").format(applicant_name))
	if not new_category:
		frappe.throw(_("New category is required."))
	if not reason:
		frappe.throw(_("Reason is required when changing category."))

	doc = frappe.get_doc("Applicant", applicant_name)
	doc.check_permission("write")

	allowed_categories = [
		opt.strip()
		for opt in (doc.meta.get_field("whether_scstobc_ncl").options or "").split("\n")
		if opt.strip()
	]
	if new_category not in allowed_categories:
		frappe.throw(_("Invalid category: {0}.").format(new_category))

	old_category = (doc.whether_scstobc_ncl or "").strip()
	old_fee = flt(doc.application_fee_amount or 0, 2)
	old_fee_status = (doc.application_fee_status or "Pending").strip()

	receipt_paid = get_application_fee_paid_amount(applicant_name)
	paid_so_far = receipt_paid if receipt_paid > 0 else flt(doc.get("application_fee_paid") or 0, 2)
	if paid_so_far <= 0 and old_fee_status == "Paid" and old_fee > 0:
		# Legacy Paid record without receipt: preserve old_fee as paid so only the delta is charged.
		paid_so_far = old_fee

	doc.whether_scstobc_ncl = new_category
	if caste_certificate is not None and caste_certificate != "":
		doc.caste_certificate = caste_certificate
	elif new_category == "General" and caste_certificate == "__clear__":
		doc.caste_certificate = None

	is_foreign = (doc.foriegn_national or "").strip() == "Yes"
	new_fee = flt(
		get_application_fee_for_category(
			program=doc.program,
			admission_cycle=doc.admission_cycle,
			category=new_category,
			is_foreign=is_foreign,
			applicant=doc,
		),
		2,
	)

	if old_fee_status == "Waived":
		balance_due = 0.0
		new_fee_status = "Waived"
	else:
		balance_due = max(0.0, flt(new_fee - paid_so_far, 2))
		if balance_due > 0:
			new_fee_status = "Partially Paid" if paid_so_far > 0 else "Pending"
		elif paid_so_far > 0 or new_fee == 0:
			new_fee_status = "Paid"
		else:
			new_fee_status = "Pending"

	doc.application_fee_amount = new_fee
	doc.application_fee_paid = paid_so_far
	doc.application_fee_balance = balance_due
	doc.application_fee_status = new_fee_status

	doc.flags.ignore_permissions = True
	doc.flags.ignore_validate_update_after_submit = True
	doc.flags.paid_finalize = True
	if new_category == "General":
		# Avoid blocking when switching away from a reserved category if old certificate was cleared.
		doc.flags.ignore_mandatory = True
	doc.save()

	from slcm.api.service.application_fee_refund_service import (
		ApplicationFeeOverpayment,
		cancel_open_application_fee_orders,
	)

	# A checkout opened for the old fee must not capture the wrong amount.
	cancel_open_application_fee_orders(applicant_name)
	sync_application_fee_assignment_for_applicant(applicant_name)
	refund_requests = ApplicationFeeOverpayment(applicant_name).reconcile(
		_("Category changed from {0} to {1}: {2}").format(old_category or _("Unset"), new_category, reason)
	)

	if cint(reevaluate_eligibility) and hasattr(doc, "create_or_update_evaluation"):
		try:
			doc.create_or_update_evaluation()
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"Eligibility re-evaluation failed for {applicant_name}")

	try:
		frappe.get_doc({
			"doctype": "Admission Audit Log",
			"reference_doctype": "Applicant",
			"reference_name": applicant_name,
			"applicant": applicant_name,
			"program": doc.program,
			"action": "Category & Fee Updated",
			"action_type": "Category Correction",
			"field_changed": "whether_scstobc_ncl",
			"old_value": old_category or "Unset",
			"new_value": new_category,
			"reason": reason,
			"remarks": (
				f"Fee: {old_fee} -> {new_fee} | Paid: {paid_so_far} | "
				f"Balance Due: {balance_due} | Status: {old_fee_status} -> {new_fee_status}"
			),
			"performed_by": frappe.session.user,
			"performed_on": frappe.utils.now(),
			"user": frappe.session.user,
			"timestamp": frappe.utils.now(),
			"legal_relevance": "Fee",
		}).insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(frappe.get_traceback(), f"Category audit log failed for {applicant_name}")

	warnings = []
	if frappe.db.exists("Merit List Applicant", {"applicant_id": applicant_name}):
		warnings.append(_("Applicant is already listed in a Merit List; verify category rank/shortlist."))
	if frappe.db.exists("Seat Selection Applicant", {"applicant_id": applicant_name}):
		warnings.append(_("Applicant has a Seat Allocation entry; verify reserved seat category."))
	active_offer = frappe.db.get_value(
		"Offer Letter",
		{"applicant": applicant_name, "status": ["not in", ["Rejected", "Withdrawn", "Expired"]]},
		"name",
	)
	if active_offer:
		warnings.append(
			_("Active Offer Letter {0} exists; review/recalculate Confirmation or Course Fee if category affects offer fees.").format(
				active_offer
			)
		)
	overpaid_amount = flt(frappe.db.get_value("Applicant", applicant_name, "application_fee_excess"), 2)
	frappe.db.commit()
	return {
		"status": "success",
		"applicant_name": applicant_name,
		"old_category": old_category,
		"new_category": new_category,
		"old_fee": old_fee,
		"new_fee": new_fee,
		"paid_amount": paid_so_far,
		"balance_due": balance_due,
		"overpaid_amount": overpaid_amount,
		"refund_requests": refund_requests,
		"application_fee_status": new_fee_status,
		"warnings": warnings,
	}
