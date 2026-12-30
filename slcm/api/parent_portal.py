"""Parent Portal API, used by the Vue app in frontend/src/parent_portal (served at /parent-portal).

Every method:
  1. requires a signed-in user allowed into the Parent Portal (Roles & Permissions > Portals),
  2. resolves the ward through get_parent_context(): only students whose Parent Details list the
     user's email (or any student, read-only, in an admin preview) — a ward id from the browser is
     never trusted; an unknown one falls back to the parent's first ward,
  3. refuses a section that Parent Portal Settings has switched off (Menu Visibility).

Payments and PDF downloads keep using the existing parent_* methods in slcm.api.student_payment
and slcm.api.student_portal, which run the same parent-of-this-student check.
"""

import frappe
from frappe import _
from frappe.utils import flt

from slcm.parent_portal import attendance, dashboard, fees, results, swipes
from slcm.parent_portal.common import class_course_names
from slcm.slcm.doctype.parent_portal_settings.parent_portal_settings import get_parent_portal_settings
from slcm.slcm.utils.parent_portal import get_parent_context
from slcm.parent_portal.view_as import viewed_parent
from slcm.utils.portal_access import require_portal_access

# Section → its Menu Visibility check in Parent Portal Settings
SECTIONS = {
	"dashboard": "show_menu_dashboard",
	"attendance": "show_menu_attendance",
	"results": "show_menu_results",
	"fees": "show_menu_fees",
}

# Settings the app needs to draw itself (colours, labels, layout, feature switches).
# Google sign-in options stay on the server (the login page reads them there).
THEME_KEYS = (
	"portal_title", "portal_subtitle", "show_logo", "nav_brand_text", "portal_favicon",
	"font_family", "font_family_css", "font_google_url", "font_size",
	"primary_color", "primary_dark", "secondary_color", "background_color", "card_background",
	"nav_bg_color", "nav_text_color", "sidebar_bg_color", "sidebar_text_color",
	"success_color", "warning_color", "danger_color", "info_color",
	"grade_excellent_color", "grade_excellent_label", "grade_good_color", "grade_good_label",
	"grade_average_color", "grade_average_label", "grade_color", "grade_fail_color", "grade_fail_label",
	"att_good_threshold", "att_warn_threshold", "att_label_good", "att_label_warn", "att_label_danger",
	"sidebar_width", "sidebar_width_css", "nav_height", "nav_height_css", "corner_style",
	"corner_radius_css", "layout_density", "sidebar_position",
	"show_fee_summary", "show_attendance_overview", "show_latest_result", "show_install_app",
	"custom_css",
)


# ── Access ──────────────────────────────────────────────────────────────────

def _settings():
	try:
		return get_parent_portal_settings()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Parent Portal: settings")
		return {}


def _menu(settings):
	return {section: bool(settings.get(field, 1)) for section, field in SECTIONS.items()}


def _require_access():
	"""The Parent Portal role, except in View as Parent (slcm.parent_portal.view_as checks the
	desk user's access instead)."""
	if not viewed_parent():
		require_portal_access("parent")


def _require_section(section, settings):
	_require_access()
	if not _menu(settings).get(section):
		frappe.throw(_("This section of the Parent Portal is turned off."), frappe.PermissionError)


def _require_ward(ctx):
	"""The builders return an empty context for a non-parent; turn that into a clear refusal."""
	if ctx.get("is_guest"):
		frappe.throw(_("Please sign in again."), frappe.AuthenticationError)
	if ctx.get("not_a_parent"):
		frappe.throw(
			_("Your account is not linked to any student record as a parent or guardian. "
			  "Please contact the Registrar's Office."),
			frappe.PermissionError,
		)


# ── Boot ────────────────────────────────────────────────────────────────────

@frappe.whitelist(methods=["GET"])
def get_boot(ward: str | None = None) -> dict:
	"""Who is signed in, their wards, the active ward and the portal's look (for a ward switch)."""
	_require_access()
	return build_boot(ward)


def build_boot(ward=None):
	"""Boot data; also embedded in the page by www/parent-portal.py so the first paint needs no call."""
	settings = _settings()
	ctx = frappe._dict()
	student = get_parent_context(ctx, ward)
	user = viewed_parent() or frappe.session.user

	boot = {
		"user": {
			"email": user,
			"full_name": ctx.get("parent_display_name") or frappe.utils.get_fullname(user) or user,
			"initial": ctx.get("parent_initial") or (user or "P")[0].upper(),
		},
		"settings": _theme(settings),
		"menu": _menu(settings),
		"not_a_parent": bool(ctx.get("not_a_parent")) or not student,
		"is_preview": bool(ctx.get("is_preview")),
		"preview_notice": ctx.get("preview_notice") or "",
		"preview_students": [],
		"view_as": _view_as(user),
		"wards": [],
		"active_ward": "",
		"ward": None,
		"alerts": {"attendance": [], "threshold": flt(settings.get("att_good_threshold") or 75)},
	}
	if boot["not_a_parent"]:
		return boot

	boot["wards"] = [
		{
			"name": w.name,
			"full_name": _full_name(w),
			"initial": (w.first_name or "S")[0].upper(),
			"status": w.student_status or "",
			"academic_year": w.academic_year or "",
		}
		for w in ctx.wards
	]
	boot["active_ward"] = ctx.active_ward
	boot["ward"] = {
		"name": ctx.active_ward,
		"full_name": ctx.ward_name,
		"initial": ctx.ward_initial,
		"photo": ctx.ward_photo,
		"status": ctx.ward_status,
		"programme": ctx.ward_programme or "",
		"batch": ctx.ward_batch,
		"academic_year": ctx.ward_academic_year,
		"term": ctx.ward_term or "",
	}
	if boot["is_preview"]:
		boot["preview_students"] = [
			{"name": s.name, "full_name": s.full_name} for s in (ctx.get("preview_students") or [])
		]
	if boot["menu"]["attendance"]:
		boot["alerts"]["attendance"] = _attendance_alerts(student.name, boot["alerts"]["threshold"])
	return boot


def _view_as(parent_email):
	"""View as Parent: who is being viewed and by whom, for the portal's banner; else None."""
	if not viewed_parent():
		return None
	row = frappe.db.get_value(
		"Student Parent", {"parenttype": "Student Master", "email": parent_email}, ["first_name", "relation"], as_dict=True
	) or {}
	viewer = frappe.session.user
	return {
		"parent_name": (row.get("first_name") or "").strip() or parent_email,
		"relation": row.get("relation") or "",
		"email": parent_email,
		"viewer": frappe.utils.get_fullname(viewer) or viewer,
	}


def _attendance_alerts(student_name, threshold):
	"""Courses below the attendance threshold, for the navbar bell on every page."""
	try:
		rows = frappe.get_all(
			"Attendance Summary",
			filters={"student": student_name},
			fields=["course", "class_name", "attendance_percentage", "eligible_for_exam"],
			ignore_permissions=True,
		)
		names = class_course_names(r.class_name for r in rows)
		return [
			{
				"class_name": r.class_name,
				"course_name": names.get(r.class_name) or r.course or r.class_name,
				"pct": round(flt(r.attendance_percentage), 1),
			}
			for r in rows
			if r.attendance_percentage is not None and flt(r.attendance_percentage) < threshold
		]
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Parent Portal: attendance alerts")
		return []


def _theme(settings):
	theme = {k: settings.get(k) for k in THEME_KEYS}
	theme["show_install_app"] = bool(int(theme.get("show_install_app") or 0))
	logo = settings.get("portal_logo") or ""
	if not logo:
		try:
			logo = frappe.db.get_single_value("Website Settings", "banner_image") or ""
		except Exception:
			logo = ""
	theme["logo"] = logo
	return theme


def _full_name(row):
	return f"{row.first_name or ''} {row.last_name or ''}".strip() or row.name


# ── Pages ───────────────────────────────────────────────────────────────────

@frappe.whitelist(methods=["GET"])
def get_dashboard(ward: str | None = None) -> dict:
	settings = _settings()
	_require_section("dashboard", settings)
	ctx = dashboard.get_context(frappe._dict(), ward)
	_require_ward(ctx)
	return _hide_switched_off(_menu(settings), {
		"ward": ctx.active_ward,
		"load_errors": ctx.load_errors or {},
		"enrolment_no": ctx.ward_enrolment_no,
		"course_count": ctx.course_count,
		"attendance": {
			"courses": [
				{"course_name": s.course_name, "pct": None if s.attendance_percentage is None else round(flt(s.attendance_percentage), 1)}
				for s in ctx.attendance_summaries
			],
			"avg": ctx.avg_attendance,
			"below": ctx.courses_below_75,
			"eligible": ctx.courses_eligible,
			"sessions": ctx.att_sessions,
			"present": ctx.att_present,
			"absent": ctx.att_absent,
		},
		"latest_result": ctx.latest_result,
		"latest_grades": ctx.latest_grades,
		"results_published_count": ctx.results_published_count,
		"fee_summary": ctx.fee_summary,
		"hostel": ctx.hostel_details if ctx.is_hosteller else None,
		"rfid_logs": ctx.rfid_logs,
		"schedules": [
			{
				"course_name": sc.course_name, "day_num": sc.day_num, "month": sc.month, "weekday": sc.weekday,
				"is_today": sc.is_today, "from_time": sc.from_time_fmt, "to_time": sc.to_time_fmt,
				"venue": sc.venue or "", "instructor": sc.instructor or "", "status": sc.status or "",
			}
			for sc in ctx.class_schedules
		],
	})


def _hide_switched_off(menu, data):
	"""A section switched off in Menu Visibility shows nothing on the dashboard either."""
	if not menu.get("attendance"):
		data["attendance"] = {"courses": [], "avg": None, "below": 0, "eligible": 0, "sessions": None, "present": None, "absent": None}
	if not menu.get("results"):
		data.update(latest_result=None, latest_grades=[], results_published_count=0)
	if not menu.get("fees"):
		data["fee_summary"] = None
	return data


@frappe.whitelist(methods=["GET"])
def get_attendance(ward: str | None = None, month: str | None = None) -> dict:
	_require_section("attendance", _settings())
	ctx = attendance.get_context(frappe._dict(), ward)
	_require_ward(ctx)
	return {
		"ward": ctx.active_ward,
		"avg": ctx.avg_attendance,
		"total": ctx.total_courses,
		"below": ctx.courses_below_75,
		"eligible": ctx.courses_eligible,
		"labels": ctx.att_labels,
		"courses": [
			{
				"course_name": s.course_display, "faculty": s.faculty, "term": s.term_name,
				"pct": s.pct, "band": s.band, "status_label": s.status_label,
				# Hours, like the percentage: attended_classes holds the hours counted (class + office
				# hours + condonation), total_class_hours the hours conducted. total_classes is a
				# session count and must not be shown against hours.
				"attended": flt(s.attended_classes), "total": flt(s.total_class_hours), "sessions": flt(s.total_classes),
				"required": s.required_pct, "shortfall": s.shortfall, "eligible": bool(s.eligible_for_exam),
			}
			for s in ctx.attendance_summaries
		],
		"calendar": attendance.get_month(ctx.student_name, month),
	}


@frappe.whitelist(methods=["GET"])
def get_attendance_month(ward: str | None = None, month: str | None = None) -> dict:
	"""One month of the attendance calendar (the page pages through months with this)."""
	_require_section("attendance", _settings())
	ctx = frappe._dict()
	student = get_parent_context(ctx, ward)
	_require_ward(ctx)
	return {"ward": ctx.active_ward, **attendance.get_month(student.name, month)}


@frappe.whitelist(methods=["GET"])
def get_swipes(
	ward: str | None = None,
	start: int = 0,
	page_length: int = 50,
	from_date: str | None = None,
	to_date: str | None = None,
) -> dict:
	"""The ward's RFID entry / exit swipes, newest first, a page at a time."""
	_require_section("dashboard", _settings())
	ctx = frappe._dict()
	student = get_parent_context(ctx, ward)
	_require_ward(ctx)
	return {"ward": ctx.active_ward, **swipes.get_page(student.name, start, page_length, from_date, to_date)}


@frappe.whitelist(methods=["GET"])
def get_results(ward: str | None = None) -> dict:
	_require_section("results", _settings())
	ctx = results.get_context(frappe._dict(), ward)
	_require_ward(ctx)
	return {
		"ward": ctx.active_ward,
		"load_error": bool(ctx.load_error),
		"results": ctx.published_results,
		"trend": ctx.gpa_chart_data,
	}


@frappe.whitelist(methods=["GET"])
def get_fees(ward: str | None = None) -> dict:
	_require_section("fees", _settings())
	ctx = fees.get_context(frappe._dict(), ward)
	_require_ward(ctx)
	if ctx.get("portal_error"):
		return {"ward": ctx.active_ward, "student": ctx.get("ward_student_name") or ctx.active_ward, "portal_error": True}

	payable = {inv.name for inv in (ctx.payable_invoices or [])}
	rows = [_charge_row(r, payable) for r in (ctx.charge_rows or [])]

	# "Pay All": every unpaid Fee Demand, paid together in one order (as before)
	pay_names, pay_items, pay_total = [], [], 0.0
	for d in ctx.fee_demands or []:
		if flt(d.outstanding_amount) > 0 and d.status not in ("Paid", "Waived", "Cancelled"):
			pay_names.append(d.name)
			pay_total += flt(d.outstanding_amount)
			pay_items.append({"label": d.fee_component or d.description or _("Charge"), "amount": d.formatted_outstanding})

	return {
		"ward": ctx.active_ward,
		"student": ctx.ward_student_name,
		"portal_error": False,
		"load_errors": ctx.load_errors or {},
		"enrolment_no": ctx.ward_enrolment_no,
		"academic_years": ctx.fee_academic_years or [],
		"has_any_fee_records": bool(ctx.has_any_fee_records),
		"has_fee_data": bool(ctx.has_fee_data),
		"has_any_dues": bool(ctx.has_any_dues),
		"payment_enabled": bool(ctx.payment_enabled),
		"payer": {"name": ctx.payer_name, "email": ctx.payer_email, "phone": ctx.payer_phone},
		"notices": {
			"scholarship_pending": bool(ctx.has_sm_inv_mismatch),
			"scholarship_diff": _inr(ctx.mismatch_diff),
			"effective_outstanding": _inr(ctx.total_outstanding),
			"invoice_outstanding": _inr(ctx.inv_outstanding_raw),
			"overpaid": bool(ctx.has_overpayment_flag),
		},
		"counts": {
			"pending": ctx.outstanding_pending_count,
			"overdue": ctx.outstanding_overdue_count,
			"settled_pct": ctx.da_pct if ctx.has_fee_demands else None,
		},
		"cards": ctx.charge_cards or [],
		"rows": rows,
		"payable_invoices": [
			{"name": inv.name, "label": inv.label, "outstanding_fmt": inv.formatted_outstanding}
			for inv in (ctx.payable_invoices or [])
		],
		"pay_all": {
			"names": pay_names, "items": pay_items, "total": pay_total, "total_fmt": _inr(pay_total),
		} if pay_names else None,
	}


_ROW_KEYS = (
	"group", "kind", "component", "sub", "due_date_fmt", "days_overdue", "amount_fmt", "paid", "paid_fmt",
	"waiver", "waiver_fmt", "outstanding", "outstanding_fmt", "gross_fmt", "status", "status_key",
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
	# An unpaid programme invoice can be paid from its own row (with several invoices the old
	# page had no way to pay them: its "View invoices to pay" pointed at a removed tab)
	row["can_pay_invoice"] = r.get("kind") == "invoice" and r.get("invoice") in payable_invoices
	return row


def _inr(amount):
	return f"₹{flt(amount):,.0f}"
