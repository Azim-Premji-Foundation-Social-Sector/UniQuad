"""Boot data of the Faculty Portal app: put in the page by www/faculty_portal.py, so the first paint
needs no API call, and returned again by slcm.api.faculty_portal.get_boot after the faculty member
saves their preferences.
"""

import frappe

from slcm.faculty_portal.access import viewable_file_url
from slcm.faculty_portal.view_as import portal_user, viewed_faculty
from slcm.slcm.doctype.faculty_portal_settings.faculty_portal_settings import get_faculty_portal_settings
from slcm.faculty_portal.identity import get_faculty_name, is_admin_preview
from slcm.utils.portal_access import has_portal_access

# Settings the app needs to draw itself. Google sign-in options stay on the server (login page).
THEME_KEYS = (
	"portal_title", "portal_subtitle", "show_logo", "nav_brand_text", "portal_favicon",
	"font_family", "font_family_css", "font_google_url", "font_size",
	"primary_color", "secondary_color", "background_color", "card_background",
	"sidebar_theme", "nav_text_color", "sidebar_active_text_color", "sidebar_menu_text_color",
	"sidebar_menu_hover_bg_color", "sidebar_menu_hover_text_color",
	"success_color", "warning_color", "danger_color", "info_color",
	"grade_excellent_color", "grade_excellent_label", "grade_good_color", "grade_good_label",
	"grade_average_color", "grade_average_label", "grade_color", "grade_fail_color", "grade_fail_label",
	"att_good_threshold", "att_warn_threshold", "att_label_good", "att_label_warn", "att_label_danger",
	"sidebar_position", "sidebar_width", "nav_height", "nav_height_css", "corner_style", "layout_density",
	"show_faculty_id_sidebar", "show_department_sidebar", "show_install_app",
	# Dashboard panels (after the faculty member's own "hide" preferences)
	"show_announcements_ticker", "show_today_schedule", "show_pending_evaluations", "show_class_statistics",
	"show_quick_actions", "show_upcoming_exams",
	# Modules
	"enable_attendance_marking", "enable_bulk_attendance", "show_student_photos_attendance",
	"enable_marks_entry", "enable_grade_remarks", "show_class_grade_statistics",
	"allow_marks_edit_after_submission",
	"enable_lms_navigation", "lms_url",
	"custom_css",
)

# Self-service gates (Faculty Portal Settings > Self-Service Permissions)
GATES = (
	"allow_theme_override", "allow_font_size_override", "allow_density_override",
	"allow_dashboard_customization",
)
PREF_FIELDS = (
	"theme_mode", "primary_color_override", "font_size_pref", "layout_density_pref",
	"hide_today_schedule", "hide_pending_evaluations", "hide_class_statistics",
)


def get_settings():
	try:
		return get_faculty_portal_settings()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Faculty Portal: settings")
		return {}


def theme(settings):
	out = {k: settings.get(k) for k in THEME_KEYS}
	for k in ("show_logo", "show_faculty_id_sidebar", "show_department_sidebar", "show_install_app", "enable_lms_navigation",
			  "show_announcements_ticker", "show_today_schedule", "show_pending_evaluations",
			  "show_class_statistics", "show_quick_actions", "show_upcoming_exams",
			  "enable_attendance_marking", "enable_bulk_attendance", "show_student_photos_attendance",
			  "enable_marks_entry", "enable_grade_remarks", "show_class_grade_statistics",
			  "allow_marks_edit_after_submission"):
		out[k] = bool(int(out.get(k) or 0))
	# The LMS link must be a web address (an admin could type "javascript:…")
	lms = (out.get("lms_url") or "").strip()
	out["lms_url"] = lms if lms.lower().startswith(("http://", "https://", "/")) else ""
	# Logo: the settings' own, else Website Settings > Banner Image
	out["logo"] = settings.get("portal_logo") or frappe.db.get_single_value("Website Settings", "banner_image") or ""
	# Inter is frappe-ui's own bundled font: no Google Fonts request for it
	if out.get("font_family") == "Inter":
		out["font_google_url"] = ""
		out["font_family_css"] = "InterVar, Inter, system-ui, -apple-system, sans-serif"
	return out


def menu(settings):
	"""Sections of the portal. Grades follows Faculty Portal Settings > Navigation Menus; the
	Helpdesk needs the helpdesk app."""
	return {
		"dashboard": True,
		"communication": True,
		"my_classes": True,
		"attendance": True,
		"marks": bool(int(settings.get("menu_grades") or 0)),
		"venue_booking": True,
		"support": "helpdesk" in frappe.get_installed_apps(),
	}


def helpdesk_path():
	"""Helpdesk agents get the full ticket list, everyone else their own tickets."""
	if "helpdesk" not in frappe.get_installed_apps():
		return ""
	user = frappe.session.user
	try:
		from helpdesk.utils import is_agent

		agent = is_agent(user)
	except Exception:
		agent = bool(frappe.db.exists("HD Agent", {"user": user}))
	return "/helpdesk/tickets" if agent else "/helpdesk/my-tickets"


def preferences(settings):
	# View as Faculty shows the faculty member's own preferences (read-only there)
	user = portal_user()
	prefs = {}
	if user not in ("Guest", "Administrator") and frappe.db.exists("Faculty Portal User Preferences", user):
		prefs = frappe.db.get_value("Faculty Portal User Preferences", user, list(PREF_FIELDS), as_dict=True) or {}
	out = {k: prefs.get(k) for k in PREF_FIELDS}
	for k in ("hide_today_schedule", "hide_pending_evaluations", "hide_class_statistics"):
		out[k] = bool(out.get(k))
	out["gates"] = {g: bool(int(settings.get(g) if settings.get(g) is not None else 1)) for g in GATES}
	return out


def build_boot():
	settings = get_settings()
	user = portal_user()
	user_doc = frappe.db.get_value("User", user, ["full_name", "user_image"], as_dict=True) or {}
	faculty_name = get_faculty_name()
	preview = is_admin_preview()

	boot = {
		"user": {
			"email": user,
			"full_name": user_doc.get("full_name") or user,
			"initial": ((user_doc.get("full_name") or user or "F")[0]).upper(),
			"photo": viewable_file_url(user_doc.get("user_image")),
		},
		"faculty": None,
		"settings": theme(settings),
		"menu": menu(settings),
		"prefs": preferences(settings),
		"not_a_faculty": not faculty_name,
		# An administrator with no Faculty records at all gets the setup screen
		"no_faculty_records": not faculty_name and preview,
		"is_preview": bool(faculty_name and preview),
		"can_open": has_portal_access("faculty"),
		"helpdesk_path": helpdesk_path(),
	}
	if not faculty_name:
		return boot

	f = frappe.db.get_value(
		"Faculty",
		faculty_name,
		["name", "faculty_id", "first_name", "last_name", "photo", "designation", "department", "is_hod", "email", "official_email_id"],
		as_dict=True,
	)
	full_name = " ".join(x.strip() for x in (f.first_name, f.last_name) if x and x.strip() not in ("", ".")) or f.name
	department = frappe.db.get_value("SLCM Department", f.department, "department_name") if f.department else ""
	boot["faculty"] = {
		"name": f.name,
		"faculty_id": f.faculty_id or f.name,
		"designation": f.designation or "",
		"department": department or f.department or "",
		"is_hod": bool(f.is_hod),
	}
	# The portal shows the faculty member (in a preview: the faculty member being previewed)
	boot["user"].update(
		{
			"full_name": full_name,
			"initial": (full_name or "F")[0].upper(),
			"photo": viewable_file_url(f.photo) or viewable_file_url(boot["user"]["photo"]),
		}
	)
	if viewed_faculty():
		_apply_view_as(boot, full_name)
	return boot


def _apply_view_as(boot: dict, full_name: str):
	"""View as Faculty: the portal shows the faculty member, and says who is viewing it."""
	viewer = frappe.session.user
	boot["view_as"] = {
		"faculty_name": full_name,
		"faculty_id": boot["faculty"]["faculty_id"],
		"viewer": frappe.utils.get_fullname(viewer) or viewer,
	}
	boot["can_open"] = True
	# Helpdesk opens as the signed-in desk user, so it would show their tickets, not the faculty member's
	boot["helpdesk_path"] = ""
	boot["menu"]["support"] = False
