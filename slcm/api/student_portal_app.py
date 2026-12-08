"""Student Portal app (frontend/src/student_portal): shell endpoints.

Each area of the portal has its own module next to this one (student_portal_<area>.py); every
endpoint starts with slcm.student_portal.access.require_student(). Payment, transcript, venue and
download endpoints the Jinja pages used (slcm.api.student_payment, slcm.api.student_portal,
slcm.api.transcript_request, slcm.api.fee_certificate) are reused unchanged.
"""

import frappe

from slcm.student_portal.access import require_student
from slcm.student_portal.boot import build_boot


@frappe.whitelist(methods=["GET"])
def get_boot() -> dict:
	require_student()
	return build_boot()


@frappe.whitelist(methods=["GET"])
def get_attention() -> dict:
	"""The bell's "Needs attention": what the student should act on now (upcoming exams, results,
	attendance shortfall, leave and grade appeal updates), worked out live. Stored notifications
	(announcements, messages) come through slcm.api.portal_notifications, so they are left out."""
	require_student()
	from slcm.api.student_portal import get_portal_notifications

	data = get_portal_notifications() or {}
	items = [
		{
			"id": n.get("id") or "",
			"type": n.get("type") or "",
			"priority": n.get("priority") or "Normal",
			"title": n.get("title") or "",
			"subtitle": n.get("subtitle") or "",
			"link": n.get("link") if str(n.get("link") or "").startswith("/student-portal") else "/student-portal",
		}
		for n in data.get("notifications") or []
		# Stored Notification Log rows carry "read"; announcements arrive as stored notifications
		if "read" not in n and n.get("type") != "announcement"
	]
	return {"items": items, "count": len(items), "urgent_count": sum(1 for i in items if i["priority"] == "Urgent")}
