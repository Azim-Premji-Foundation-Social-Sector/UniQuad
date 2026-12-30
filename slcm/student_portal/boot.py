"""Boot data of the Student Portal app: put in the page by www/student_portal.py, so the first paint
needs no API call, and returned again by slcm.api.student_portal_app.get_boot.
"""

import frappe

from slcm.slcm.doctype.student_portal_settings.student_portal_settings import get_student_portal_settings
from slcm.student_portal.access import get_student_name, portal_user, viewable_file_url
from slcm.student_portal.view_as import viewed_student
from slcm.utils.portal_access import has_portal_access

# Settings the app needs to draw itself. Google sign-in options, fee reminder e-mails and print
# formats stay on the server.
THEME_KEYS = (
	"portal_title", "portal_subtitle", "show_logo", "nav_brand_text", "portal_logo", "portal_favicon",
	"font_family", "font_family_css", "font_google_url", "font_size",
	"primary_color", "secondary_color", "background_color", "card_background",
	"nav_bg_color", "nav_text_color", "sidebar_bg_color", "sidebar_text_color",
	"success_color", "warning_color", "danger_color", "info_color",
	"grade_color", "grade_excellent_color", "grade_excellent_label", "grade_good_color", "grade_good_label",
	"grade_average_color", "grade_average_label", "grade_fail_color", "grade_fail_label",
	"att_good_threshold", "att_warn_threshold", "att_label_good", "att_label_warn", "att_label_danger",
	"sidebar_position", "sidebar_width", "nav_height", "nav_height_css", "corner_style", "layout_density",
	"show_student_id_sidebar", "show_install_app",
	# Dashboard panels
	"show_announcements_ticker", "show_cgpa", "show_today_classes", "show_fee_summary",
	"show_quick_actions", "show_course_insights", "show_enrollment_info",
	# Pages
	"enable_counter_payment_fees", "enable_counter_payment_re_exam", "enable_counter_payment_improvement",
	"enable_improvement_exam_menu", "show_uploaded_documents",
	# Important links on the dashboard
	"academic_calendar", "student_handbook", "examination_guidelines",
	"custom_css",
)

GOOGLE_FONTS = {
	"Merriweather": "https://fonts.googleapis.com/css2?family=Merriweather:ital,wght@0,300;0,400;0,700;0,900;1,400&display=swap",
	"Poppins": "https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700&display=swap",
}

BOOL_KEYS = (
	"show_logo", "show_student_id_sidebar", "show_install_app", "show_announcements_ticker", "show_cgpa", "show_today_classes",
	"show_fee_summary", "show_quick_actions", "show_course_insights", "show_enrollment_info",
	"enable_counter_payment_fees", "enable_counter_payment_re_exam", "enable_counter_payment_improvement",
	"enable_improvement_exam_menu", "show_uploaded_documents",
)

# Page key -> the Student Portal Settings check that switches it on. Pages without a setting
# (hostel, leave requests, notifications) are always on. The Jinja portal ignored these checks
# (except Placements); the app honours them, and require_student(section=…) refuses the page's API.
MENU_SETTINGS = {
	"dashboard": "menu_dashboard",
	"announcements": "menu_announcements",
	"courses": "menu_courses",
	"attendance": "menu_attendance",
	"timetable": "menu_timetable",
	"enrollment": "menu_enrollment",
	"exam_timetable": "menu_exam_schedule",
	"exam_schedule": "menu_exam_schedule",
	"results": "menu_results",
	"grade_appeal": "menu_grade_appeal",
	"re_exam": "enable_re_exam_menu",
	"fees": "menu_fees",
	"fee_certificate": "menu_fees",
	"transcript_request": "menu_transcript_request",
	"documents": "menu_documents",
	"venue_booking": "menu_venue_booking",
	"placement": "menu_placement",
	"profile": "menu_profile",
	"support": "menu_helpdesk",
}
ALWAYS_ON = ("hostel", "leave_request", "notifications")


def get_settings() -> dict:
	try:
		return get_student_portal_settings()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Portal: settings")
		return {}


def theme(settings: dict) -> dict:
	out = {k: settings.get(k) for k in THEME_KEYS}
	for k in BOOL_KEYS:
		out[k] = bool(int(out.get(k) or 0))
	# Logo: the settings' own, else Website Settings > Banner Image (as the Jinja navbar)
	out["logo"] = settings.get("portal_logo") or frappe.db.get_single_value("Website Settings", "banner_image") or ""
	# Important links: only real addresses (a Data/Attach field could hold "javascript:…")
	for k in ("academic_calendar", "student_handbook", "examination_guidelines"):
		v = (out.get(k) or "").strip()
		out[k] = v if v.lower().startswith(("http://", "https://", "/")) else ""
	# The settings only carry a Google Fonts address for Roboto; the Jinja portal loaded Merriweather
	# and Poppins from a fixed link, so the app asks for the chosen one here.
	if not out.get("font_google_url") and out.get("font_family") in GOOGLE_FONTS:
		out["font_google_url"] = GOOGLE_FONTS[out["font_family"]]
	# Inter is frappe-ui's own bundled font: no Google Fonts request for it
	if out.get("font_family") == "Inter":
		out["font_google_url"] = ""
		out["font_family_css"] = "InterVar, Inter, system-ui, -apple-system, sans-serif"
	return out


def menu(settings: dict | None = None) -> dict:
	"""Which pages are on. Helpdesk also needs the helpdesk app."""
	settings = settings if settings is not None else get_settings()
	out = {key: bool(int(settings.get(field) if settings.get(field) is not None else 1)) for key, field in MENU_SETTINGS.items()}
	for key in ALWAYS_ON:
		out[key] = True
	if "helpdesk" not in frappe.get_installed_apps():
		out["support"] = False
	return out


def helpdesk_path() -> str:
	"""Helpdesk agents get the full ticket list, everyone else their own tickets."""
	if "helpdesk" not in frappe.get_installed_apps():
		return ""
	try:
		from helpdesk.utils import is_agent

		agent = is_agent(frappe.session.user)
	except Exception:
		agent = bool(frappe.db.exists("HD Agent", {"user": frappe.session.user}))
	return "/helpdesk/tickets" if agent else "/helpdesk/my-tickets"


def _ordinal_year(val) -> str:
	try:
		n = int(val)
	except (TypeError, ValueError):
		return str(val or "")
	suffix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
	return f"{n}{suffix} Year"


def student_summary(student_name: str) -> dict:
	"""Who is signed in: navbar, sidebar and the account menu (as the Jinja _set_student_nav)."""
	from slcm.slcm.utils.exam_schedule import get_student_programme

	s = frappe.db.get_value(
		"Student Master",
		student_name,
		["name", "first_name", "registration_id", "passport_size_photo", "batch", "current_term", "current_year", "academic_year", "student_status",
		 "is_hosteller"],
		as_dict=True,
	) or frappe._dict()
	# first_name is the "Full Name" field (Student Master has no middle/last name fields)
	full_name = s.first_name or student_name
	try:
		programme = get_student_programme(student_name) or ""
	except Exception:
		programme = ""
	return {
		"name": student_name,
		"full_name": full_name,
		"student_id": s.registration_id or student_name,
		"photo": viewable_file_url(s.passport_size_photo),
		"programme": programme,
		"department": "",  # Student Master has no department field (only stale columns on old sites)
		"batch": s.batch or "",
		"current_term": s.current_term or "",
		"year_of_study": _ordinal_year(s.current_year) if s.current_year else "",
		"academic_year": s.academic_year or "",
		"status": s.student_status or "",
		"is_hosteller": bool(s.is_hosteller),
	}


def build_boot() -> dict:
	settings = get_settings()
	user = frappe.session.user
	user_doc = frappe.db.get_value("User", user, ["full_name", "user_image"], as_dict=True) or {}
	student_name = get_student_name()

	boot = {
		"user": {
			"email": user,
			"full_name": user_doc.get("full_name") or user,
			"initial": ((user_doc.get("full_name") or user or "S")[0]).upper(),
			"photo": viewable_file_url(user_doc.get("user_image")),
		},
		"student": None,
		"settings": theme(settings),
		"menu": menu(settings),
		"not_a_student": not student_name,
		"can_open": has_portal_access("student"),
		"helpdesk_path": helpdesk_path(),
		"view_as": None,
	}
	if not student_name:
		return boot

	student = student_summary(student_name)
	boot["student"] = student
	boot["user"].update(
		{
			"full_name": student["full_name"],
			"initial": (student["full_name"] or "S")[0].upper(),
			"photo": student["photo"] or boot["user"]["photo"],
		}
	)
	if viewed_student():
		_apply_view_as(boot, student)
	return boot


def _apply_view_as(boot: dict, student: dict):
	"""View as Student: the portal shows the student, and says who is viewing it."""
	viewer = frappe.session.user
	boot["view_as"] = {
		"student": student["name"],
		"student_name": student["full_name"],
		"student_id": student["student_id"],
		"viewer": frappe.utils.get_fullname(viewer) or viewer,
	}
	boot["user"]["email"] = portal_user()
	boot["can_open"] = True
	# Helpdesk opens as the signed-in desk user, so it would show their tickets, not the student's:
	# the page stays in the menu (as the student sees it) but shows a notice instead of the frame
	boot["helpdesk_path"] = ""
