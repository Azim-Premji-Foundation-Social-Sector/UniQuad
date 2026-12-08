"""Student Portal: Fees & Payments page data (pages/Fees.vue) and the dashboard's outstanding figure.

A port of the old Jinja page (www/student-portal/fees.py). Every fee figure, status rule and
eligibility check is the same; the Summary rows and cards come from the code the Parent Portal
shares (slcm.slcm.fee.portal_charges), so both portals always show the same numbers.

Differences from the old page, all display-neutral:
* per-invoice look-ups (payments, receipts, components, gateway attempts) are batched;
* the old page wrote Student Master (fee backfill, "auto-heal" of fee_payment_status) during a GET.
  GET requests are rolled back, so those writes never persisted: the backfill now only fills the
  figures in memory (exactly what the page showed) and the status write is gone;
* fields the page never displayed (fee structure breakdown, concession approver names, refund
  bank details) are no longer queried.
"""

import frappe
from frappe.utils import flt, formatdate, getdate, today

from slcm.slcm.fee.portal_charges import (
	charge_cards,
	charge_rows,
	demand_type_cards,
	has_outstanding_dues,
	is_unpaid_exam_demand,
	re_exam_and_fine_rows,
)
from slcm.student_portal.access import viewable_file_url

_IN_FLIGHT = ("Payment Initiated", "Authorized")


def _fmt_inr(amount):
	return f"₹{flt(amount or 0):,.0f}"


def _fmt_date(value):
	return formatdate(value, "dd MMM yyyy") if value else ""


# ── Public ─────────────────────────────────────────────────────────────────────


def build(student: str) -> dict:
	"""Everything the Fees page shows for `student` (the signed-in student's own record)."""
	try:
		ctx = load(student)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Portal Fees")
		return {"portal_error": True}

	errors = ctx.load_errors
	payable = {inv.name for inv in ctx.payable_invoices}
	# Several unpaid invoices: the old "Pay Outstanding" showed the total of all of them but charged
	# only the newest one, less the whole unapplied scholarship (audit S2). Instead each invoice is
	# paid from its own row (create_payment_order charges exactly its outstanding) — unless a
	# scholarship is still to be applied, which only the Finance Office can split across invoices.
	several = len(payable) > 1
	hold_for_scholarship = several and bool(ctx.has_sm_inv_mismatch)
	per_invoice = several and not hold_for_scholarship
	rows = [_charge_row(r, payable if per_invoice else set()) for r in ctx.charge_rows]

	# "Pay All": every unpaid Fee Demand, paid together in one order (as before)
	pay_names, pay_items, pay_total = [], [], 0.0
	for d in ctx.fee_demands:
		if flt(d.outstanding_amount) > 0 and d.status not in ("Paid", "Waived", "Cancelled"):
			pay_names.append(d.name)
			pay_total += flt(d.outstanding_amount)
			pay_items.append({"label": d.fee_component or d.description or "Charge", "amount": d.formatted_outstanding})

	summary_ok = bool(ctx.has_fee_data and not errors.get("summary"))
	has_sc = bool(ctx.has_concessions or ctx.has_credit_notes or errors.get("concessions") or errors.get("credits"))
	has_ph = bool(ctx.payment_history or errors.get("payments") or errors.get("receipts"))
	has_inv = bool(ctx.has_invoices or errors.get("invoices"))

	return {
		"portal_error": False,
		"load_errors": errors,
		"student": ctx.student_card,
		"academic_years": ctx.fee_academic_years,
		"has_any_fee_records": bool(ctx.has_any_fee_records),
		"summary_ok": summary_ok,
		"has_any_dues": bool(ctx.has_any_dues),
		"payment_enabled": bool(ctx.payment_enabled),
		"notices": {
			"sm_fallback": bool(ctx.use_sm_fallback and not errors.get("summary")),
			"scholarship_pending": bool(ctx.has_sm_inv_mismatch and not errors.get("summary")),
			"scholarship_diff": _fmt_inr(ctx.mismatch_diff),
			"effective_outstanding": _fmt_inr(ctx.total_outstanding),
			"invoice_outstanding": _fmt_inr(ctx.inv_outstanding_raw),
			"overpaid": bool(ctx.has_overpayment_flag and not errors.get("summary")),
		},
		"counts": {
			"show": bool(ctx.outstanding_rows or ctx.has_fee_demands),
			"pending": ctx.outstanding_pending_count,
			"overdue": ctx.outstanding_overdue_count,
			"settled_pct": ctx.da_pct if ctx.has_fee_demands else None,
			"credit_fmt": ctx.formatted_total_credit if flt(ctx.total_available_credit) > 0 else "",
		},
		"cards": ctx.charge_cards,
		"rows": rows,
		"rows_incomplete": bool(
			(errors.get("invoices") or errors.get("re_exams") or errors.get("hostel_fines")) and ctx.summary_rows
		),
		"pay_all": {"names": pay_names, "items": pay_items, "total": pay_total, "total_fmt": _fmt_inr(pay_total)}
		if pay_names
		else None,
		# Programme fees still due: "Pay Outstanding" (online), "Pay at Counter" or a note
		"programme_due": {
			"amount_fmt": _fmt_inr(ctx.total_outstanding),
			# "single": Pay Outstanding · "per_invoice": Pay on each invoice row · "finance": contact Finance
			"mode": "finance" if hold_for_scholarship else ("per_invoice" if per_invoice else "single"),
		}
		if summary_ok and ctx.has_dues
		else None,
		"show_no_outstanding": bool(
			not errors.get("demands")
			and not (ctx.has_fee_demands or ctx.has_fee_refunds or has_sc or has_ph or has_inv)
			and not ctx.summary_rows
		),
		"printed_on": _fmt_date(today()),
	}


def outstanding_summary(student: str) -> tuple[float | None, int]:
	"""(the Fees page's overall "Outstanding" card amount, overdue + pending charge count) for
	the dashboard; (None, 0) when the figures cannot be worked out."""
	try:
		ctx = load(student)
		if not ctx.charge_cards:
			return 0.0, 0
		overall = ctx.charge_cards[0]
		return flt(overall.outstanding), int(overall.overdue or 0) + int(overall.pending or 0)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Portal: outstanding summary")
		return None, 0


_ROW_KEYS = (
	"group", "kind", "component", "sub", "due_date_fmt", "days_overdue", "gross_fmt", "paid", "paid_fmt",
	"waiver", "waiver_fmt", "outstanding", "outstanding_fmt", "status", "status_key",
	"receipt", "receipt_items", "re_exam_receipt", "receipt_kind", "receipt_doc", "invoice", "demand_name",
	"academic_year", "is_paid",
)
_DETAIL_KEYS = (
	"kind", "date_fmt", "title", "sub", "amount_fmt", "status", "receipt", "re_exam_receipt",
	"receipt_kind", "receipt_doc",
)


def _charge_row(r, payable_invoices):
	row = {k: r.get(k) for k in _ROW_KEYS}
	row["details"] = [{k: d.get(k) for k in _DETAIL_KEYS} for d in (r.get("details") or [])]
	row["can_pay_invoice"] = r.get("kind") == "invoice" and r.get("invoice") in payable_invoices
	return row


# ── The old get_context, without the page chrome ──────────────────────────────


def load(student_name: str) -> frappe._dict:
	"""The old page's context for one student (same names, same rules)."""
	ctx = frappe._dict()
	errors = {}
	ctx.load_errors = errors

	student = frappe.get_doc("Student Master", student_name)
	_fill_missing_fee_figures(student)

	sm_total_fee = flt(student.total_program_fee or 0)
	# discount_amount is the scholarship actually applied; scholarship_amount the admin-entered one
	sm_scholarship = flt(student.discount_amount or 0) or flt(student.scholarship_amount or 0)
	sm_paid_raw = flt(student.total_paid_amount or 0)
	sm_net = flt(student.net_program_fee or 0) or max(sm_total_fee - sm_scholarship, 0)
	# Paid can exceed net payable (data entry / overpayment): clamp for display
	sm_paid = min(sm_paid_raw, sm_net) if sm_net > 0 else sm_paid_raw
	sm_outstanding = max(sm_net - sm_paid, 0)

	# Status from the numbers; keep an in-flight gateway status while nothing is paid yet
	stored_status = student.fee_payment_status or "Unpaid"
	if sm_net > 0:
		if sm_outstanding <= 0:
			sm_fee_status = "Paid"
		elif sm_paid > 0:
			sm_fee_status = "Partially Paid"
		else:
			sm_fee_status = stored_status if stored_status in _IN_FLIGHT else "Unpaid"
	else:
		sm_fee_status = stored_status or "Unpaid"

	# ── Fee Invoices ───────────────────────────────────────
	try:
		invoices = frappe.get_all(
			"Fee Invoice",
			filters={"student": student_name},
			fields=[
				"name", "academic_term", "program", "academic_year", "invoice_date", "due_date",
				"total_amount", "scholarship_amount", "final_payable_amount",
				"paid_amount", "outstanding_amount", "status",
			],
			order_by="creation desc",
			ignore_permissions=True,
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Portal Fees: invoices")
		invoices = []
		errors["invoices"] = True
		errors["summary"] = True

	# Scholarship: Student Master first, else what the invoices carry (admission pipeline)
	if not sm_scholarship and invoices:
		sm_scholarship = sum(flt(i.scholarship_amount or 0) for i in invoices)

	# Invoices, when there are any, drive the summary; else the Student Master figures
	use_sm_for_summary = sm_total_fee > 0 and not invoices
	_shape_invoices(invoices)
	ctx.invoices = invoices
	ctx.has_invoices = bool(invoices)

	if use_sm_for_summary:
		ctx.update(
			use_sm_fallback=sm_outstanding > 0,
			total_payable=sm_net,
			total_paid=sm_paid,
			total_outstanding=sm_outstanding,
			total_scholarship=sm_scholarship,
			has_dues=sm_outstanding > 0,
			sm_fee_status=sm_fee_status,
			has_overpayment_flag=sm_paid_raw > sm_net and sm_net > 0,
			has_sm_inv_mismatch=False,
			mismatch_diff=0.0,
			inv_outstanding_raw=sm_outstanding,
		)
	else:
		inv_payable = sum(flt(i.final_payable_amount or 0) for i in invoices)
		inv_paid = sum(flt(i.get("paid_amount") or 0) for i in invoices)
		inv_outstanding = sum(flt(i.get("outstanding_amount") or 0) for i in invoices)
		inv_scholarship = sum(flt(i.scholarship_amount or 0) for i in invoices)

		if inv_payable > 0:
			if inv_outstanding <= 0:
				agg_status = "Paid"
			elif inv_paid > 0:
				agg_status = "Partially Paid"
			else:
				agg_status = sm_fee_status if sm_fee_status in _IN_FLIGHT else "Unpaid"
		else:
			agg_status = sm_fee_status or ""

		# Scholarship on the Student Master not yet applied to the invoice(s)
		sm_sch_rounded = round(sm_scholarship, 2)
		inv_sch_rounded = round(inv_scholarship, 2)
		has_mismatch = (
			sm_sch_rounded > inv_sch_rounded
			and abs(sm_sch_rounded - inv_sch_rounded) > 0.5
			and inv_payable > 0
		)
		effective_outstanding = inv_outstanding
		if has_mismatch:
			pending_sch = round(sm_scholarship - inv_scholarship, 2)
			effective_outstanding = max(inv_outstanding - pending_sch, 0)

		ctx.update(
			use_sm_fallback=False,
			total_payable=inv_payable,
			total_paid=inv_paid,
			total_outstanding=effective_outstanding,
			total_scholarship=sm_scholarship,
			has_dues=effective_outstanding > 0,
			sm_fee_status=agg_status,
			has_overpayment_flag=inv_paid > inv_payable and inv_payable > 0,
			has_sm_inv_mismatch=has_mismatch,
			mismatch_diff=round(sm_scholarship - inv_scholarship, 2),
			inv_outstanding_raw=inv_outstanding,
		)

	_load_receipts(ctx, student_name, errors)
	_load_concessions(ctx, student_name, errors)
	_load_demands(ctx, student_name, errors)
	_load_refunds(ctx, student_name, errors)
	_load_credit_notes(ctx, student_name, errors)
	_load_re_exams(ctx, student_name, errors)
	_load_hostel_fines(ctx, student_name, errors)

	try:
		from slcm.slcm.fee.payment_gateway import EASEBUZZ, RAZORPAY, is_ready

		ctx.payment_enabled = is_ready(RAZORPAY) or is_ready(EASEBUZZ)
	except Exception:
		ctx.payment_enabled = False

	ctx.student_card = _student_card(student)
	ctx.student_academic_year = ctx.student_card["academic_year"]

	_build_view_model(ctx, errors, student_name)
	return ctx


def _fill_missing_fee_figures(student):
	"""Students created before the fee auto-fetch hook have no programme fee on their record:
	work it out from the programme's fee structure (in memory, as the old page displayed it)."""
	if flt(student.total_program_fee):
		return
	try:
		from slcm.slcm.doctype.student_master.student_master import (
			_get_valid_fee_structure_for_program,
			_student_fs_args,
		)
		from slcm.slcm.utils.exam_schedule import get_student_programme

		program = get_student_programme(student.name)
		if not program:
			return
		fs = _get_valid_fee_structure_for_program(program, **_student_fs_args(student))
		if not fs or not flt(fs.total_amount):
			return
		total_fee = flt(fs.total_amount)
		pct = flt(student.scholarship_percentage or 0)
		amt = flt(student.scholarship_amount or 0)
		if student.applying_scholarship == "Yes" and pct:
			discount = round((total_fee * pct) / 100, 2)
		elif student.applying_scholarship == "Yes" and amt:
			discount = min(amt, total_fee)
		else:
			discount = 0
		student.fee_structure = fs.name
		student.total_program_fee = total_fee
		student.discount_amount = discount
		student.net_program_fee = total_fee - discount
		student.outstanding_balance = max(total_fee - discount - flt(student.total_paid_amount or 0), 0)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Fee backfill failed")


def _student_card(student):
	from slcm.slcm.doctype.academic_term.academic_term import get_current_term
	from slcm.slcm.utils.exam_schedule import get_student_programme

	enrollment_ay = ""
	try:
		enrollment = frappe.get_all(
			"Student Enrollment",
			filters={"student": student.name, "status": "Enrolled"},
			fields=["name"],
			order_by="creation desc",
			limit=1,
			ignore_permissions=True,
		)
		if enrollment:
			from slcm.slcm.doctype.student_enrollment.student_enrollment import get_current_log

			log = get_current_log(enrollment[0].name)
			enrollment_ay = (log.academic_year if log else "") or ""
	except Exception:
		enrollment_ay = ""
	try:
		programme = get_student_programme(student.name) or ""
	except Exception:
		programme = ""
	try:
		term = student.get("current_term") or get_current_term() or ""
	except Exception:
		term = student.get("current_term") or ""
	full_name = " ".join(x for x in (student.first_name, student.middle_name, student.last_name) if x)
	return {
		"full_name": full_name or student.name,
		"student_id": student.registration_id or student.name,
		"photo": viewable_file_url(student.passport_size_photo),
		"status": student.get("student_status") or "",
		"programme": programme,
		"term": str(term or ""),
		"batch": student.batch or "",
		"academic_year": student.get("academic_year") or enrollment_ay or "",
	}


def _shape_invoices(invoices):
	"""Per-invoice figures, payments, receipts and components (old page, batched)."""
	if not invoices:
		return
	names = [inv.name for inv in invoices]

	try:
		entries = frappe.get_all(
			"Fee Payment Entry",
			filters={"parent": ["in", names]},
			fields=["parent", "payment", "payment_date", "amount", "payment_mode"],
			order_by="payment_date desc",
			ignore_permissions=True,
		)
		refs = {}
		pay_docs = list({e.payment for e in entries if e.payment})
		if pay_docs:
			refs = dict(
				frappe.get_all(
					"Fee Payment", filters={"name": ["in", pay_docs]}, fields=["name", "reference_number"],
					as_list=True, ignore_permissions=True,
				)
			)
		payments_by_inv = {}
		for e in entries:
			payments_by_inv.setdefault(e.parent, []).append(frappe._dict(
				payment=e.payment, payment_date=e.payment_date, amount=e.amount, payment_mode=e.payment_mode,
				reference_number=refs.get(e.payment) or "", rzp_status="Captured", is_rzp_only=False,
			))
	except Exception:
		payments_by_inv = {}

	# Gateway attempts with a known outcome (not Pending / Queued; Completed ones are payments above)
	try:
		for ir in frappe.get_all(
			"Integration Request",
			filters={
				"reference_doctype": "Fee Invoice",
				"reference_docname": ["in", names],
				"status": ["not in", ["Pending", "Queued", "Completed"]],
			},
			fields=["name", "modified", "status", "payment_id", "reference_docname"],
			order_by="modified desc",
			ignore_permissions=True,
		):
			payments_by_inv.setdefault(ir.reference_docname, []).append(frappe._dict(
				payment=ir.payment_id or ir.name, payment_date=ir.modified, amount=0, payment_mode="",
				rzp_status=ir.status, is_rzp_only=True,
			))
	except Exception:
		pass

	try:
		receipts_by_inv = {}
		for fp in frappe.get_all(
			"Fee Payment",
			filters={"fee_invoice": ["in", names], "status": "Submitted", "receipt": ["is", "set"]},
			fields=["fee_invoice", "receipt", "reference_number", "payment_mode", "amount", "payment_date"],
			ignore_permissions=True,
		):
			receipts_by_inv.setdefault(fp.fee_invoice, []).append({
				"receipt_name": fp.receipt,
				"reference_number": fp.reference_number or "",
				"payment_mode": fp.payment_mode or "",
				"formatted_amount": _fmt_inr(fp.amount),
				"payment_date": fp.payment_date,
			})
	except Exception:
		receipts_by_inv = None

	try:
		components_by_inv = {}
		for c in frappe.db.sql(
			"""SELECT fcc.parent, fcc.component_name, fcc.amount, fcc.total_amount,
				COALESCE(fc.component_type, 'Other') AS component_type
			FROM `tabFee Component Child` fcc
			LEFT JOIN `tabFee Component` fc ON fcc.fee_component = fc.name
			WHERE fcc.parent IN %(names)s AND fcc.parenttype = 'Fee Invoice'
			ORDER BY fcc.idx""",
			{"names": tuple(names)},
			as_dict=True,
		):
			components_by_inv.setdefault(c.parent, []).append(c)
	except Exception:
		components_by_inv = {}

	today_ = getdate(today())
	for inv in invoices:
		payable = flt(inv.final_payable_amount or 0)
		paid = flt(inv.paid_amount or 0)
		if payable > 0:
			paid = min(paid, payable)
		outstanding = max(payable - paid, 0)

		stored = inv.status or "Unpaid"
		if stored == "Cancelled":
			status = "Cancelled"
		elif payable > 0 and outstanding <= 0:
			status = "Paid"
		elif payable > 0 and paid > 0:
			status = "Partially Paid"
		else:
			status = stored if stored != "Paid" else "Unpaid"

		inv["eff_status"] = status
		inv["is_overdue"] = bool(
			status not in ("Paid", "Cancelled") and inv.due_date and getdate(inv.due_date) < today_
		)
		inv["can_pay"] = status not in ("Paid", "Cancelled") and outstanding > 0
		inv["formatted_payable"] = _fmt_inr(payable)
		inv["formatted_outstanding"] = _fmt_inr(outstanding)
		inv["outstanding_amount"] = outstanding
		inv["paid_amount"] = paid
		inv["payments"] = payments_by_inv.get(inv.name, [])
		if receipts_by_inv is None:
			inv["receipts"] = []
		else:
			inv["receipts"] = receipts_by_inv.get(inv.name, [])
		inv["has_receipt"] = bool(inv["receipts"])
		inv["fee_components"] = components_by_inv.get(inv.name, [])


def _load_receipts(ctx, student_name, errors):
	try:
		txns = frappe.get_all(
			"Fee Receipt",
			filters={"student": student_name, "status": "Active"},
			fields=[
				"name", "receipt_date", "amount", "payment_mode", "reference_number",
				"transaction_date", "academic_year", "bank_name", "fee_payment",
			],
			order_by="receipt_date desc",
			ignore_permissions=True,
		)
		for t in txns:
			t["formatted_amount"] = _fmt_inr(t.amount)
		ctx.all_transactions = txns
		ctx.has_transactions = bool(txns)
	except Exception:
		ctx.all_transactions = []
		ctx.has_transactions = False
		errors["receipts"] = True


def _load_concessions(ctx, student_name, errors):
	try:
		ctx.has_concessions = bool(frappe.get_all(
			"Fee Concession", filters={"student": student_name}, pluck="name", limit=1, ignore_permissions=True,
		))
	except Exception:
		ctx.has_concessions = False
		errors["concessions"] = True


def _load_demands(ctx, student_name, errors):
	try:
		demands = frappe.get_all(
			"Fee Demand",
			filters={"student": student_name, "status": ["not in", ["Cancelled"]]},
			fields=[
				"name", "fee_component", "description", "demand_type",
				"demand_date", "due_date", "status", "academic_year",
				"original_amount", "waiver_amount", "net_payable",
				"paid_amount", "credit_adjusted", "outstanding_amount",
				"trigger_ref_doctype", "trigger_ref_name",
			],
			order_by="due_date asc, creation asc",
			ignore_permissions=True,
		)
		# Unpaid exam fees are paid on the Re-Exam / Results pages, not from Fees & Payments
		demands = [d for d in demands if not is_unpaid_exam_demand(d)]
		today_ = getdate(today())
		overdue = []
		for d in demands:
			d["formatted_outstanding"] = _fmt_inr(d.outstanding_amount)
			d["due_date_fmt"] = _fmt_date(d.due_date)
			if d.due_date and d.status not in ("Paid", "Waived"):
				diff = (getdate(d.due_date) - today_).days
				d["days_overdue"] = abs(diff) if diff < 0 else 0
				d["is_demand_overdue"] = diff < 0
			else:
				d["days_overdue"] = 0
				d["is_demand_overdue"] = False
			if d.status == "Overdue" or d["is_demand_overdue"]:
				overdue.append(d)

		ctx.fee_demands = demands
		ctx.has_fee_demands = bool(demands)
		ctx.overdue_total = sum(flt(d.outstanding_amount) for d in overdue)
		total_amt = sum(flt(d.net_payable) for d in demands)
		paid_amt = sum(flt(d.paid_amount) + flt(d.credit_adjusted) for d in demands)
		ctx.da_outstanding = sum(
			flt(d.outstanding_amount) for d in demands if d.status not in ("Paid", "Waived", "Cancelled")
		)
		ctx.da_pct = round(paid_amt / total_amt * 100) if total_amt > 0 else 0
	except Exception:
		ctx.fee_demands = []
		ctx.has_fee_demands = False
		ctx.overdue_total = 0
		ctx.da_outstanding = 0
		ctx.da_pct = 0
		errors["demands"] = True


def _load_refunds(ctx, student_name, errors):
	try:
		ctx.has_fee_refunds = bool(frappe.get_all(
			"Fee Refund", filters={"student": student_name, "status": ["not in", ["Reversed"]]},
			pluck="name", limit=1, ignore_permissions=True,
		))
	except Exception:
		ctx.has_fee_refunds = False
		errors["refunds"] = True


def _load_credit_notes(ctx, student_name, errors):
	try:
		notes = frappe.get_all(
			"Student Credit Note",
			filters={"student": student_name, "status": ["in", ["Active", "Exhausted"]]},
			fields=["name", "available_credit", "status"],
			ignore_permissions=True,
		)
		ctx.has_credit_notes = bool(notes)
		ctx.total_available_credit = sum(flt(n.available_credit) for n in notes if n.status == "Active")
		ctx.formatted_total_credit = _fmt_inr(ctx.total_available_credit)
	except Exception:
		ctx.has_credit_notes = False
		ctx.total_available_credit = 0
		ctx.formatted_total_credit = "₹0"
		errors["credits"] = True


def _load_re_exams(ctx, student_name, errors):
	try:
		re_exams = frappe.get_all(
			"Re Exam Registration",
			filters={"student": student_name, "status": "Registered"},
			fields=["name", "exam_plan", "course", "re_exam_fee", "payment_status"],
			order_by="creation desc",
			ignore_permissions=True,
		)
		courses = list({r.course for r in re_exams if r.course})
		names = dict(
			frappe.get_all("Course", filters={"name": ["in", courses]}, fields=["name", "course_name"], as_list=True)
		) if courses else {}
		for r in re_exams:
			r["course_name"] = names.get(r.course) or r.course or ""
			r["exam_plan_name"] = r.exam_plan or ""
			r["can_pay"] = False  # paid on the Re-Exam page
		ctx.re_exam_fees = re_exams
		ctx.has_re_exam_fees = bool(re_exams)
	except Exception:
		ctx.re_exam_fees = []
		ctx.has_re_exam_fees = False
		errors["re_exams"] = True


def _load_hostel_fines(ctx, student_name, errors):
	try:
		fines = frappe.get_all(
			"Hostel Fine",
			filters={"student": student_name, "status": ["in", ["Unpaid", "Paid"]]},
			fields=["name", "reason", "amount", "fine_date", "status"],
			order_by="fine_date desc",
			ignore_permissions=True,
		)
		ctx.hostel_fines = fines
		ctx.has_hostel_fines = bool(fines)
	except Exception:
		ctx.hostel_fines = []
		ctx.has_hostel_fines = False
		errors["hostel_fines"] = True


def _build_view_model(ctx, errors, student_name):
	"""The old page's display shaping (Summary rows, cards, counts, history, years)."""
	invoices = ctx.invoices or []

	mismatch = flt(ctx.mismatch_diff) if ctx.has_sm_inv_mismatch else 0
	for inv in invoices:
		comps = inv.get("fee_components") or []
		inv["label"] = comps[0].component_name if len(comps) == 1 else "Programme Fee"
		status = inv.get("eff_status") or inv.status or "Unpaid"
		if inv.is_overdue and status not in ("Paid", "Cancelled", "Partially Paid"):
			status = "Overdue"
		inv["display_status"] = status
		inv["due_date_fmt"] = _fmt_date(inv.due_date)
		# Unapplied scholarship: the same per-invoice adjustment the page always showed
		out = flt(inv.outstanding_amount)
		inv["eff_outstanding"] = max(out - mismatch, 0) if (mismatch and out > 0) else out

	ctx.payable_invoices = [inv for inv in invoices if inv.can_pay]

	reexam_due = [
		r for r in ctx.re_exam_fees
		if flt(r.re_exam_fee) > 0 and r.payment_status not in ("Paid", "Refunded", "Cancelled")
	]
	fines_due = [f for f in ctx.hostel_fines if f.status == "Unpaid" and flt(f.amount) > 0]
	ctx.demand_outstanding = flt(ctx.da_outstanding)
	ctx.other_outstanding = (
		ctx.demand_outstanding + sum(flt(r.re_exam_fee) for r in reexam_due) + sum(flt(f.amount) for f in fines_due)
	)

	# Everything still payable (the old "Summary rows"): drives the pending / overdue counts
	rows = []
	for inv in ctx.payable_invoices:
		rows.append(frappe._dict(due_date=inv.due_date, is_overdue=bool(inv.is_overdue), is_paid=False))
	for d in ctx.fee_demands:
		if flt(d.outstanding_amount) <= 0 or d.status in ("Paid", "Waived", "Cancelled"):
			continue
		rows.append(frappe._dict(
			due_date=d.due_date, is_overdue=bool(d.status == "Overdue" or d.is_demand_overdue), is_paid=False,
		))
	try:
		rows += re_exam_and_fine_rows(student_name, ctx.re_exam_fees, ctx.hostel_fines)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Portal Fees: re-exam / fine rows")
		errors["re_exams"] = True
	ctx.summary_rows = rows

	ctx.demand_type_cards = demand_type_cards(ctx.fee_demands)
	try:
		ctx.charge_rows = charge_rows(student_name, ctx.fee_demands, invoices, ctx.re_exam_fees, ctx.hostel_fines)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Portal Fees: charge rows")
		ctx.charge_rows = []
		errors["demands"] = True
	ctx.charge_cards = charge_cards(ctx.charge_rows)
	ctx.has_any_dues = has_outstanding_dues(ctx, errors)
	ctx.outstanding_rows = [r for r in rows if not r.get("is_paid")]
	ctx.outstanding_overdue_count = sum(1 for r in ctx.outstanding_rows if r.is_overdue)
	ctx.outstanding_pending_count = len(ctx.outstanding_rows) - ctx.outstanding_overdue_count

	ctx.payment_history = _payment_history(ctx, invoices, errors)

	years = {inv.academic_year for inv in invoices if inv.academic_year}
	years |= {d.academic_year for d in ctx.fee_demands if d.get("academic_year")}
	years |= {t.academic_year for t in ctx.all_transactions if t.get("academic_year")}
	if ctx.student_academic_year:
		years.add(ctx.student_academic_year)
	ctx.fee_academic_years = sorted(years, reverse=True)

	ctx.has_fee_data = bool(flt(ctx.total_payable) > 0 or invoices)
	ctx.has_any_fee_records = bool(
		ctx.has_fee_data or ctx.has_fee_demands or ctx.has_transactions
		or ctx.has_concessions or ctx.has_fee_refunds or ctx.has_credit_notes
		or ctx.has_re_exam_fees or ctx.has_hostel_fines or errors
	)


def _payment_history(ctx, invoices, errors):
	"""Whether there is any payment history (the old page used it to decide its empty state)."""
	try:
		history = []
		merged = set()
		for inv in invoices:
			for p in inv.get("payments") or []:
				history.append(p)
				if not p.get("is_rzp_only"):
					merged.add(p.get("payment"))
		history += [t for t in ctx.all_transactions if t.get("fee_payment") not in merged]
		return history
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Portal Fees: payment history")
		errors["payments"] = True
		return []
