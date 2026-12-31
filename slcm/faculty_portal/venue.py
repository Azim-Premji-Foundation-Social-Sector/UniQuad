"""Venue Booking for faculty: their own requests and cancelling a pending one. Creating a booking
is slcm.api.faculty_portal.create_venue_booking; the room list comes from the Venue Booking
DocType's get_venue_query (venue type, capacity, allowed roles, free in the chosen time)."""

import frappe
from frappe import _
from frappe.utils import formatdate, get_datetime

from slcm.faculty_portal.view_as import portal_user

# Status → label shown to faculty (the filter and the badge use the same words)
STATUS_LABELS = {
	"Pending Allotment": "Pending",
	"Allotted": "Approved",
	"Rejected": "Rejected",
	"Cancelled": "Cancelled",
}


def _mine():
	return {"owner": portal_user(), "requester_type": "Faculty"}


def my_bookings():
	rows = frappe.get_all(
		"Venue Booking",
		filters=_mine(),
		fields=["name", "event_name", "venue_type", "venue", "start_datetime", "end_datetime", "status",
				"expected_attendees", "reason", "admin_remarks", "creation"],
		order_by="start_datetime desc",
		limit=500,
		ignore_permissions=True,  # the user's own bookings only (owner filter)
	)
	counts = dict.fromkeys(STATUS_LABELS, 0)
	for status, n in frappe.db.sql(
		"""SELECT status, COUNT(*) FROM `tabVenue Booking`
		   WHERE owner = %(owner)s AND requester_type = 'Faculty' GROUP BY status""",
		{"owner": portal_user()},
	):
		counts[status or "Pending Allotment"] = counts.get(status or "Pending Allotment", 0) + n
	venue_names = dict(
		frappe.get_all("Venue Master", filters={"name": ["in", list({r.venue for r in rows if r.venue})]},
					   fields=["name", "venue_name_or_number"], as_list=True, ignore_permissions=True)
	) if rows else {}

	out = []
	for r in rows:
		start, end = get_datetime(r.start_datetime), get_datetime(r.end_datetime)
		status = r.status or "Pending Allotment"
		out.append({
			"name": r.name,
			"event_name": r.event_name or "",
			"venue_type": r.venue_type or "",
			"venue": r.venue or "",
			"venue_name": venue_names.get(r.venue) or r.venue or "",
			"start": str(r.start_datetime or ""),
			"end": str(r.end_datetime or ""),
			"start_fmt": formatdate(start, "dd MMM yyyy") + ", " + start.strftime("%I:%M %p") if start else "",
			"end_fmt": (end.strftime("%I:%M %p") if start and end and start.date() == end.date()
						else (formatdate(end, "dd MMM yyyy") + ", " + end.strftime("%I:%M %p")) if end else ""),
			"status": status,
			"status_label": STATUS_LABELS.get(status, status),
			"attendees": r.expected_attendees or 0,
			"reason": r.reason or "",
			"admin_remarks": r.admin_remarks or "",
			"can_cancel": status == "Pending Allotment",
		})
	return {
		"bookings": out,
		"counts": {
			"total": sum(counts.values()),
			"pending": counts.get("Pending Allotment", 0),
			"approved": counts.get("Allotted", 0),
			"rejected": counts.get("Rejected", 0),
			"cancelled": counts.get("Cancelled", 0),
		},
		"status_labels": STATUS_LABELS,
	}


def cancel_booking(name):
	booking = frappe.db.get_value("Venue Booking", name, ["owner", "requester_type", "status"], as_dict=True)
	if not booking or booking.owner != portal_user() or booking.requester_type != "Faculty":
		frappe.throw(_("You can only cancel your own bookings."), frappe.PermissionError)
	if (booking.status or "Pending Allotment") != "Pending Allotment":
		frappe.throw(_("Only bookings that are still pending can be cancelled."))
	# System action after the owner check above: the controller protects `status` from
	# non-admin edits, and cancelling one's own pending request is allowed (as in the Student Portal)
	frappe.db.set_value("Venue Booking", name, "status", "Cancelled")
	return {"status": "Cancelled"}
