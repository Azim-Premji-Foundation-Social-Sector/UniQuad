# Copyright (c) 2025, Nishanth and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class AttendanceLog(Document):
	# Logs are converted into Student Attendance by the scheduled processor
	# (attendance_log.process_attendance_logs.process_pending_logs), which
	# matches each tap against the session's Time Table venue.
	pass


def has_permission(doc, ptype=None, user=None, debug=False):
	"""hooks.py has_permission: open / save a record only when the list rule
	(slcm.permissions.attendance_log_query_conditions) would show it to the user."""
	from slcm.permissions import attendance_log_query_conditions
	from slcm.slcm.doctype.attendance_session.row_permission import row_allowed

	return row_allowed(doc, user, attendance_log_query_conditions)
