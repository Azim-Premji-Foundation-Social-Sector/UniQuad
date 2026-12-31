"""Student Portal app, Academics area: Courses, Attendance, Enrollment, Leave Requests.

Every endpoint starts with require_student(section=…): guests, users without the Student Portal
role, users without a Student Master and pages switched off in Student Portal Settings are
refused. The student is always the signed-in user's own; no endpoint takes a student name.
"""

import frappe

from slcm.student_portal import attendance, courses, enrollment, leave_request
from slcm.student_portal.access import require_student


@frappe.whitelist(methods=["GET"])
def get_courses() -> dict:
	student = require_student(section="courses")
	return courses.build(student)


@frappe.whitelist(methods=["GET"])
def get_attendance() -> dict:
	student = require_student(section="attendance")
	return attendance.build(student)


@frappe.whitelist(methods=["GET"])
def get_attendance_month(month: str | None = None) -> dict:
	"""One month ("YYYY-MM") of the attendance calendar; the month is validated by the builder."""
	student = require_student(section="attendance")
	return attendance.month(student, month)


@frappe.whitelist(methods=["GET"])
def get_enrollment() -> dict:
	student = require_student(section="enrollment")
	return enrollment.build(student)


@frappe.whitelist(methods=["GET"])
def get_leave_requests() -> dict:
	student = require_student(section="leave_request")
	return leave_request.build(student)


@frappe.whitelist(methods=["POST"])
def submit_leave_request(from_date: str, to_date: str, reason: str) -> dict:
	student = require_student(section="leave_request")
	return leave_request.submit(student, from_date, to_date, reason)
