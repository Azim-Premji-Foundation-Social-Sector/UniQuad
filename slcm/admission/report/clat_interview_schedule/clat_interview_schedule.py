"""Interview slots of a CLAT round and the candidates in each (to check an uploaded Slot Sheet)."""

import frappe
from frappe import _
from frappe.utils import cint, format_date

from slcm.admission.clat.interview_slots import _hm, _label

INACTIVE = ("Withdrawn", "Cancelled", "Rejected")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.admission_round:
		return columns(), [], None, None, []
	doc = frappe.get_doc("CLAT Admission Round", filters.admission_round)
	doc.check_permission("read")

	# permission-aware: a verifier sees only the candidates assigned to them
	candidates = frappe.get_list(
		"CLAT Admission Candidate",
		filters={
			"admission_round": doc.name,
			"interview_date": ["is", "set"],
			"status": ["not in", INACTIVE],
		},
		fields=[
			"name",
			"candidate_name",
			"admit_card_number",
			"clat_rank",
			"status",
			"interview_status",
			"interview_date",
			"interview_time",
			"meeting_link",
			"meeting_id",
			"meeting_passcode",
			"interview_mail_sent_on",
		],
		order_by="clat_rank asc",
		limit_page_length=0,
	)
	by_slot = {}
	for c in candidates:
		by_slot.setdefault((str(c.interview_date), c.interview_time), []).append(c)

	data, seen = [], set()
	totals = frappe._dict(slots=0, seats=0, assigned=0, mailed=0, link_ok=0)
	for s in sorted(doc.interview_slots, key=lambda s: (str(s.slot_date), _hm(s.from_time))):
		if filters.slot_date and str(s.slot_date) != str(filters.slot_date):
			continue
		key = (str(s.slot_date), _label(s.from_time, s.to_time))
		seen.add(key)
		rows = by_slot.get(key, [])
		link = (s.meeting_link or "").strip()
		mailed = sum(1 for c in rows if c.interview_mail_sent_on)
		same_link = sum(1 for c in rows if (c.meeting_link or "").strip() == link)
		totals.slots += 1
		totals.seats += cint(s.capacity)
		totals.assigned += len(rows)
		totals.mailed += mailed
		totals.link_ok += same_link
		data.append(
			{
				"label": f"{format_date(s.slot_date)} · {key[1]}",
				"indent": 0,
				"is_slot": 1,
				"seats": f"{len(rows)} / {cint(s.capacity)}",
				"mailed": f"{mailed} / {len(rows)}" if rows else "",
				"meeting_link": link,
				"meeting_id": s.meeting_id,
				"passcode": s.passcode,
				"waiting_room": _("Yes") if cint(s.waiting_room) else _("No"),
				"details_ok": (
					_("All match")
					if same_link == len(rows)
					else _("{0} differ").format(len(rows) - same_link)
				)
				if rows
				else "",
			}
		)
		data += [_candidate_row(c, link) for c in rows]

	# candidates whose date/time matches no slot of the round (scheduled one by one)
	others = [
		c
		for k, rows in by_slot.items()
		if k not in seen
		for c in rows
		if not filters.slot_date or str(c.interview_date) == str(filters.slot_date)
	]
	if others:
		data.append(
			{"label": _("Not in a slot of this round"), "indent": 0, "is_slot": 1, "seats": str(len(others))}
		)
		data += [_candidate_row(c, None) for c in others]

	summary = [
		{"label": _("Slots"), "value": totals.slots, "datatype": "Int"},
		{"label": _("Candidates in slots"), "value": totals.assigned, "datatype": "Int", "indicator": "Blue"},
		{"label": _("Free seats"), "value": max(totals.seats - totals.assigned, 0), "datatype": "Int"},
		{
			"label": _("Mail sent"),
			"value": totals.mailed,
			"datatype": "Int",
			"indicator": "Green" if totals.mailed == totals.assigned else "Orange",
		},
		{
			"label": _("Slot details match"),
			"value": totals.link_ok,
			"datatype": "Int",
			"indicator": "Green" if totals.link_ok == totals.assigned else "Red",
		},
	]
	return columns(), data, None, None, summary


def _candidate_row(c, slot_link):
	link = (c.meeting_link or "").strip()
	return {
		"label": c.candidate_name,
		"indent": 1,
		"candidate": c.name,
		"admit_card_number": c.admit_card_number,
		"clat_rank": c.clat_rank,
		"status": c.status,
		"interview_status": c.interview_status,
		"meeting_link": link,
		"meeting_id": c.meeting_id,
		"passcode": c.meeting_passcode,
		"mailed": frappe.utils.format_datetime(c.interview_mail_sent_on, "dd-MM-yyyy HH:mm")
		if c.interview_mail_sent_on
		else _("Not sent"),
		"details_ok": "" if slot_link is None else (_("Yes") if link == slot_link else _("Different link")),
	}


def columns():
	return [
		{"fieldname": "label", "label": _("Slot / Candidate"), "fieldtype": "Data", "width": 260},
		{
			"fieldname": "candidate",
			"label": _("Candidate ID"),
			"fieldtype": "Link",
			"options": "CLAT Admission Candidate",
			"width": 150,
		},
		{"fieldname": "admit_card_number", "label": _("Admit Card"), "fieldtype": "Data", "width": 110},
		{"fieldname": "clat_rank", "label": _("Rank"), "fieldtype": "Int", "width": 70},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 150},
		{"fieldname": "seats", "label": _("Candidates / Seats"), "fieldtype": "Data", "width": 130},
		{"fieldname": "mailed", "label": _("Mail Sent"), "fieldtype": "Data", "width": 140},
		{"fieldname": "details_ok", "label": _("Slot Details Updated"), "fieldtype": "Data", "width": 150},
		{"fieldname": "meeting_link", "label": _("Meeting Link"), "fieldtype": "Data", "width": 220},
		{"fieldname": "meeting_id", "label": _("Meeting ID"), "fieldtype": "Data", "width": 120},
		{"fieldname": "passcode", "label": _("Passcode"), "fieldtype": "Data", "width": 100},
		{"fieldname": "waiting_room", "label": _("Waiting Room"), "fieldtype": "Data", "width": 110},
		{"fieldname": "interview_status", "label": _("Interview"), "fieldtype": "Data", "width": 110},
	]
