"""Student Portal app, Home area: Dashboard, Announcements, Timetable, Profile, Documents.

Every endpoint starts with require_student(section=…): signed in, Student Portal role, a Student
Master, and the page switched on in Student Portal Settings. The student is always the signed-in
user's own record; no endpoint takes a student name.

Reused unchanged (they check the student themselves): slcm.api.student_portal.get_student_calendar,
submit_bank_details, upload_bank_passbook, download_student_record_pdf,
download_student_master_document; slcm.slcm.doctype.time_table.google_calendar_sync.sync_student_calendar.
"""

import frappe

from slcm.student_portal import announcements, dashboard, documents, profile, timetable
from slcm.student_portal.access import require_student
from slcm.student_portal.boot import get_settings


@frappe.whitelist(methods=["GET"])
def get_dashboard() -> dict:
	student = require_student(section="dashboard")
	return dashboard.build(student, get_settings())


@frappe.whitelist(methods=["GET"])
def get_announcements() -> dict:
	student = require_student(section="announcements")
	return announcements.build(student)


@frappe.whitelist(methods=["GET"])
def get_timetable() -> dict:
	student = require_student(section="timetable")
	return timetable.build(student)


@frappe.whitelist(methods=["GET"])
def get_profile() -> dict:
	student = require_student(section="profile")
	return profile.build(student)


@frappe.whitelist(methods=["POST"])
def add_guardian(
	first_name: str,
	relation: str,
	last_name: str | None = None,
	phone: str | None = None,
	email: str | None = None,
	occupation: str | None = None,
) -> dict:
	"""Add a parent / guardian to the signed-in student's record (moved from the old profile.py,
	which api_guard blocked for website users, and slcm.api.student_portal.add_guardian, which had
	no validation and accepted GET)."""
	student = require_student(section="profile")
	return profile.add_guardian(student, first_name, last_name, relation, phone, email, occupation)


@frappe.whitelist(methods=["GET"])
def get_documents() -> dict:
	student = require_student(section="documents")
	settings = get_settings()
	show = bool(
		int(
			settings.get("show_uploaded_documents")
			if settings.get("show_uploaded_documents") is not None
			else 1
		)
	)
	return documents.build(student, show)
