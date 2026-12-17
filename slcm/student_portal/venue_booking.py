"""Venue Booking page: the student's venue requests (newest first) with counts per status, and the
venue types for the new-booking form.

Ported from the old www/student-portal/venue_booking.py. A booking is the student's when it is
linked to their Student Master or they created it (as the old page). The writes and the room
checks stay in slcm.api.student_portal (submit / cancel / update attachment / availability) and the
room list in the Venue Booking DocType's get_venue_query, as the old page used them.
"""

import frappe
from frappe.utils import cstr, format_datetime, get_datetime

from slcm.student_portal.access import viewable_file_url

STATUSES = ("Pending Allotment", "Allotted", "Rejected", "Cancelled")
# Old page wording: Pending / Approved / Rejected / Cancelled
STATUS_LABELS = {"Pending Allotment": "Pending", "Allotted": "Approved", "Rejected": "Rejected", "Cancelled": "Cancelled"}


def build(student: str) -> dict:
	from slcm.student_portal.access import portal_user

	# The student's login, also in View as Student (not the viewing desk user's own bookings)
	user = portal_user()
	rows = frappe.db.sql(
		"""
		SELECT DISTINCT
			vb.name, vb.event_name, vb.venue_type, vb.venue, vb.capacity,
			vb.start_datetime, vb.end_datetime, vb.status, vb.reason, vb.attachment,
			vb.admin_remarks, vb.expected_attendees, vb.creation, vb.student, vb.owner
		FROM `tabVenue Booking` vb
		LEFT JOIN `tabStudent Master` sm ON sm.name = vb.student
		WHERE vb.docstatus IN (0, 1)
		  AND (
				vb.student = %(student)s
			 OR vb.owner = %(user)s
			 OR sm.user = %(user)s
			 OR sm.email = %(user)s
			 OR sm.official_email_id = %(user)s
		  )
		ORDER BY vb.creation DESC
		LIMIT 100
		""",
		{"student": student, "user": user},
		as_dict=True,
	)

	venue_ids = list({r.venue for r in rows if r.venue})
	venues = {}
	if venue_ids:
		venues = {
			v.name: v
			for v in frappe.get_all(
				"Venue Master",
				filters={"name": ["in", venue_ids]},
				fields=["name", "venue_name_or_number", "capacity"],
				ignore_permissions=True,  # names of the venues in the student's own bookings
			)
		}

	bookings = []
	for r in rows:
		status = r.status or "Pending Allotment"
		v = venues.get(r.venue) or frappe._dict()
		bookings.append({
			"name": r.name,
			"event_name": r.event_name or "",
			"venue_type": r.venue_type or "",
			"venue": r.venue or "",
			"venue_name": v.venue_name_or_number or r.venue or "",
			"capacity": r.capacity or v.capacity or 0,
			"start": _dt(r.start_datetime),
			"end": _dt(r.end_datetime),
			"status": status,
			"status_label": STATUS_LABELS.get(status, status),
			"attendees": r.expected_attendees or 0,
			"reason": r.reason or "",
			"admin_remarks": r.admin_remarks or "",
			"attachment": viewable_file_url("" if r.attachment == "null" else r.attachment),
			# The rules of slcm.api.student_portal.cancel_venue_booking / update_venue_booking_attachment
			"can_cancel": status == "Pending Allotment" and r.student == student,
			"can_attach": status == "Pending Allotment" and (r.student == student or r.owner == user),
		})

	counts = {"total": len(bookings)}
	for key, status in (("pending", "Pending Allotment"), ("approved", "Allotted"), ("rejected", "Rejected"), ("cancelled", "Cancelled")):
		counts[key] = sum(1 for b in bookings if b["status"] == status)

	return {"bookings": bookings, "counts": counts, "venue_types": venue_types()}


def venue_types() -> list[str]:
	from slcm.slcm.doctype.venue_type.venue_type import allowed_venue_types

	return allowed_venue_types()


def _dt(value) -> dict:
	"""{"value": "YYYY-MM-DD HH:MM:SS", "label": "dd/MM/yyyy hh:mm a"} (the old page's format)."""
	if not value:
		return {"value": "", "label": ""}
	dt = get_datetime(value)
	return {"value": cstr(dt), "label": format_datetime(dt, "dd/MM/yyyy hh:mm a")}
