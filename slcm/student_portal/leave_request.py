"""Leave Requests page of the Student Portal app (old www/student-portal/leave-request.html +
leave_request.py). The old submit lived under slcm.www.*, which the api_guard blocks for website
users, so applying for leave never worked from the portal; submit() now sits behind
slcm.api.student_portal_academics.submit_leave_request with the same rules plus a few more
(reason required on the server, a length limit, no overlapping open request).
"""

import frappe
from frappe import _
from frappe.utils import date_diff, getdate, today

DOCTYPE = "Student Leave Applications"
HISTORY_LIMIT = 50
REASON_MAX = 2000


def build(student: str) -> dict:
	rows = frappe.get_all(
		DOCTYPE,
		filters={"student": student},
		fields=[
			"name",
			"from_date",
			"to_date",
			"total_leave_days",
			"reason",
			"status",
			"submitted_on",
			"admin_remarks",
			"reviewed_on",
		],
		order_by="creation desc",
		limit=HISTORY_LIMIT,
		ignore_permissions=True,  # the student's own requests
	)
	requests = [
		{
			"name": r.name,
			"from_date": str(r.from_date or ""),
			"to_date": str(r.to_date or ""),
			"days": int(r.total_leave_days or 0),
			"reason": r.reason or "",
			"status": r.status or "Pending",
			"submitted_on": str(r.submitted_on or ""),
			"reviewed_on": str(getdate(r.reviewed_on)) if r.reviewed_on else "",
			"admin_remarks": r.admin_remarks or "",
		}
		for r in rows
	]
	return {
		"requests": requests,
		"counts": {
			"total": len(requests),
			"Pending": sum(1 for r in requests if r["status"] == "Pending"),
			"Approved": sum(1 for r in requests if r["status"] == "Approved"),
			"Rejected": sum(1 for r in requests if r["status"] == "Rejected"),
		},
	}


def submit(student: str, from_date: str, to_date: str, reason: str) -> dict:
	reason = (reason or "").strip()
	if not from_date or not to_date:
		frappe.throw(_("Please select valid dates."))
	try:
		start, end = getdate(from_date), getdate(to_date)
	except Exception:
		frappe.throw(_("Please select valid dates."))
	days = date_diff(end, start) + 1
	if days <= 0:
		frappe.throw(_("To Date must be on or after From Date."))
	if not reason:
		frappe.throw(_("Please provide a reason."))
	if len(reason) > REASON_MAX:
		frappe.throw(_("Please keep the reason under {0} characters.").format(REASON_MAX))

	overlap = frappe.db.get_value(
		DOCTYPE,
		{
			"student": student,
			"status": ["in", ["Pending", "Approved"]],
			"from_date": ["<=", end],
			"to_date": [">=", start],
		},
		"name",
	)
	if overlap:
		frappe.throw(_("You already have a leave request for these dates ({0}).").format(overlap))

	sm = (
		frappe.db.get_value(
			"Student Master", student, ["first_name", "middle_name", "last_name"], as_dict=True
		)
		or {}
	)
	full_name = " ".join(x for x in (sm.get("first_name"), sm.get("middle_name"), sm.get("last_name")) if x)
	doc = frappe.get_doc(
		{
			"doctype": DOCTYPE,
			"student": student,
			"student_name": full_name or student,
			"from_date": str(start),
			"to_date": str(end),
			"total_leave_days": days,
			"reason": reason,
			"status": "Pending",
			"submitted_on": today(),
		}
	)
	# The student's own request (student set from require_student above, never from the client);
	# as the old page. The controller keeps it Pending for anyone who can't review leave.
	doc.insert(ignore_permissions=True)
	return {"name": doc.name, "days": days}
