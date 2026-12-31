"""Hostel Management page: the student's accommodation, hall leader, warden, remarks and complaints.

Ported from the old www/student-portal/hostel.py. Resident = the Student Master "Is Hosteller" flag
or an Active Student Hostel Profile; hostel / room / bed come from the profile first, then the
Student Master's Residence fields; the active Hostel Allocation wins over the Student Master
fields for dates, status and remarks. The writes (complaint, hostel leave) are in
slcm.api.student_portal_services.
"""

import frappe
from frappe import _
from frappe.utils import cstr, getdate, nowdate

COMPLAINT_TYPES = ("Maintenance", "Discipline", "Cleanliness", "Food", "Other")
SEVERITIES = ("Low", "Medium", "High", "Critical")


def build(student: str) -> dict:
	s = frappe.db.get_value(
		"Student Master",
		student,
		["is_hosteller", "hostel", "hostel_room", "hostel_bed", "hostel_block", "key_number",
		 "allocation_date", "allocation_end_date", "residence_agreement_signed", "keys_handed_over",
		 "hostel_status", "hostel_remarks"],
		as_dict=True,
	) or frappe._dict()

	profile = frappe.db.get_value(
		"Student Hostel Profile",
		{"student": student},
		["current_hostel", "current_room", "current_bed", "status"],
		as_dict=True,
	) or frappe._dict()

	is_hosteller = bool(s.is_hosteller) or profile.status == "Active"
	complaints = _complaints(student)
	out = {
		"is_hosteller": is_hosteller,
		"complaints": complaints,
		"open_complaints": sum(1 for c in complaints if c["status"] in ("Open", "In Progress")),
	}
	if not is_hosteller:
		return out

	hostel_id = profile.current_hostel or s.hostel
	room_id = profile.current_room or s.hostel_room
	bed_id = profile.current_bed or s.hostel_bed

	hostel = frappe._dict()
	warden = frappe._dict()
	if hostel_id:
		hostel = frappe.db.get_value(
			"Hostel", hostel_id,
			["hostel_name", "hostel_code", "hostel_type", "hall_leader_name", "hall_leader_contact", "hall_leader_email"],
			as_dict=True,
		) or frappe._dict()
		wardens = frappe.get_all(
			"Hostel Warden",
			filters={"parent": hostel_id, "parenttype": "Hostel", "status": "Active"},
			fields=["warden_name", "warden_contact", "warden_email"],
			order_by="idx asc",
			limit=1,
			ignore_permissions=True,  # the warden of the student's own hostel
		)
		warden = wardens[0] if wardens else frappe._dict()

	room = frappe.db.get_value("Hostel Room", room_id, ["room_number", "floor"], as_dict=True) if room_id else None
	room = room or frappe._dict()
	bed_no = frappe.db.get_value("Hostel Bed", bed_id, "bed_no") if bed_id else ""

	alloc = frappe.db.get_value(
		"Hostel Allocation",
		{"student": student, "is_active": 1},
		["from_date", "to_date", "keys_handed_over", "status", "remarks"],
		as_dict=True,
	)
	if not alloc:
		alloc = frappe._dict(
			from_date=s.allocation_date,
			to_date=s.allocation_end_date,
			keys_handed_over=s.keys_handed_over,
			status=s.hostel_status,
			remarks=s.hostel_remarks,
		)

	today = getdate(nowdate())
	start = getdate(alloc.from_date) if alloc.from_date else None
	end = getdate(alloc.to_date) if alloc.to_date else None

	out.update({
		"hostel": {
			"name": hostel.hostel_name or hostel_id or "",
			"code": hostel.hostel_code or "",
			"type": hostel.hostel_type or "",
			"block": s.hostel_block or "",
		},
		"room": {"number": room.room_number or room_id or "", "floor": cstr(room.floor)},
		"bed": cstr(bed_no),
		"key_number": s.key_number or "",
		"keys_handed_over": bool(alloc.keys_handed_over),
		"allocation": {
			"from_date": cstr(alloc.from_date),
			"to_date": cstr(alloc.to_date),
			"status": alloc.status or "",
			"remarks": alloc.remarks or "",
		},
		"tenure": tenure(start, today) if start and start <= today else "",
		"days_to_end": (end - today).days if end else None,
		"hall_leader": _person(hostel.hall_leader_name, hostel.hall_leader_contact, hostel.hall_leader_email),
		"warden": _person(warden.warden_name, warden.warden_contact, warden.warden_email),
	})
	return out


def _person(name, phone, email) -> dict | None:
	if not name:
		return None
	return {"name": name, "phone": cstr(phone).strip(), "email": cstr(email).strip()}


def _complaints(student: str) -> list[dict]:
	rows = frappe.get_all(
		"Hostel Complaint",
		filters={"student": student},
		fields=["name", "complaint_type", "severity", "description", "status", "resolution_details", "creation"],
		order_by="creation desc",
		limit=20,
		ignore_permissions=True,  # the student's own complaints (student filter)
	)
	return [
		{
			"name": r.name,
			"type": r.complaint_type or "Complaint",
			"severity": r.severity or "",
			"description": r.description or "",
			"status": r.status or "Open",
			"resolution": r.resolution_details or "",
			"date": cstr(getdate(r.creation)),
		}
		for r in rows
	]


def tenure(start, today) -> str:
	"""'3 months', '1 year 2 months', '12 days' — how long the student has been a resident."""
	months = (today.year - start.year) * 12 + (today.month - start.month) - (1 if today.day < start.day else 0)
	if months <= 0:
		days = (today - start).days
		return f"{days} day{'s' if days != 1 else ''}" if days else _("Since today")
	years, months = divmod(months, 12)
	parts = []
	if years:
		parts.append(f"{years} year{'s' if years != 1 else ''}")
	if months:
		parts.append(f"{months} month{'s' if months != 1 else ''}")
	return " ".join(parts)


# ── Writes (called from slcm.api.student_portal_services) ─────────────────────

def submit_complaint(student: str, complaint_type: str, severity: str, description: str) -> dict:
	complaint_type = cstr(complaint_type).strip()
	severity = cstr(severity).strip() or "Medium"
	description = cstr(description).strip()
	if complaint_type not in COMPLAINT_TYPES:
		frappe.throw(_("Please choose a complaint type."))
	if severity not in SEVERITIES:
		frappe.throw(_("Please choose a severity."))
	if not description:
		frappe.throw(_("Please describe the problem."))
	if len(description) > 2000:
		frappe.throw(_("The description can be at most 2000 characters."))
	doc = frappe.get_doc({
		"doctype": "Hostel Complaint",
		"student": student,
		"complaint_type": complaint_type,
		"severity": severity,
		"description": description,
		"status": "Open",
	})
	# The student's own complaint; Hostel Complaint has no portal-role permission
	doc.insert(ignore_permissions=True)
	return {"name": doc.name, "status": "Open"}


def submit_leave_request(student: str, from_date: str, to_date: str, reason: str) -> dict:
	try:
		start, end = getdate(from_date), getdate(to_date)
	except Exception:
		frappe.throw(_("Please enter valid dates."))
	if not start or not end:
		frappe.throw(_("From Date and To Date are required."))
	if start > end:
		frappe.throw(_("From Date cannot be after To Date"))
	reason = cstr(reason).strip()
	if len(reason) > 2000:
		frappe.throw(_("The reason can be at most 2000 characters."))
	doc = frappe.get_doc({
		"doctype": "Hostel Leave Request",
		"student": student,
		"from_date": start,
		"to_date": end,
		"reason": reason,
		"status": "Pending",
	})
	# The student's own request; Hostel Leave Request has no portal-role permission
	doc.insert(ignore_permissions=True)
	return {"name": doc.name, "status": "Pending"}
