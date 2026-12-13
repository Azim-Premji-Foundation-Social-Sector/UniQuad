"""Student Portal: Services area (Hostel Management, Venue Booking, Placements).

Every endpoint starts with require_student(section=...): Guests, users without the Student Portal
role, users without a Student Master and pages switched off in Student Portal Settings are refused.
The student is never taken from the client. The Helpdesk page (section "support") embeds the
Helpdesk app and has no endpoint here.

Venue Booking writes stay in slcm.api.student_portal (submit_venue_booking, cancel_venue_booking,
update_venue_booking_attachment) and the room list in the Venue Booking DocType's get_venue_query,
which the old page used too.
"""

import frappe

from slcm.student_portal.access import require_student

# ── Hostel Management ────────────────────────────────────────────────────────

@frappe.whitelist(methods=["GET"])
def get_hostel() -> dict:
	from slcm.student_portal.hostel import build

	return build(require_student(section="hostel"))


@frappe.whitelist(methods=["POST"])
def submit_hostel_complaint(complaint_type: str, severity: str, description: str) -> dict:
	"""Moved from the old www hostel page (it had no form for it). Same fields, now validated."""
	from slcm.student_portal.hostel import submit_complaint

	return submit_complaint(require_student(section="hostel"), complaint_type, severity, description)


@frappe.whitelist(methods=["POST"])
def submit_hostel_leave_request(from_date: str, to_date: str, reason: str | None = None) -> dict:
	"""Moved from the old www hostel page (it had no form for it). Same fields, now validated."""
	from slcm.student_portal.hostel import submit_leave_request

	return submit_leave_request(require_student(section="hostel"), from_date, to_date, reason or "")


# ── Venue Booking ────────────────────────────────────────────────────────────

@frappe.whitelist(methods=["GET"])
def get_venue_bookings() -> dict:
	from slcm.student_portal.venue_booking import build

	return build(require_student(section="venue_booking"))


# ── Placements ───────────────────────────────────────────────────────────────

@frappe.whitelist(methods=["GET"])
def get_placement() -> dict:
	from slcm.student_portal.placement import build

	return build(require_student(section="placement"))


@frappe.whitelist(methods=["POST"])
def apply_for_opportunity(opportunity: str) -> dict:
	"""Moved from slcm.www.student-portal.placement (blocked for website users by api_guard)."""
	from slcm.student_portal.placement import apply

	return apply(require_student(section="placement"), opportunity)
