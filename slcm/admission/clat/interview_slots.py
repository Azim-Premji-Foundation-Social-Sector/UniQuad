# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Interview slots by Excel: one row per Zoom meeting.

1. download_slot_sheet: the round's slots, plus enough new rows (dates and times inside the
   verification window) for every candidate still waiting for an interview, at most
   `interview_slot_capacity` (Settings, default 8) per slot. The office creates one Zoom meeting
   per row with the Waiting Room on and pastes its link, Meeting ID and Passcode.
2. import_slot_sheet: checks every row and saves nothing if any row is wrong. Slots are added or
   updated (matched on date + start time), never removed. Rows without a link are skipped.
3. CLATAdmissionRound.assign_interview_slots then fills the slots in rank order and mails each
   candidate their own slot's link, Meeting ID and Passcode (in the background for a large round).
"""

import re
from datetime import date, datetime, time, timedelta

import frappe
from frappe import _
from frappe.utils import add_days, cint, get_datetime, getdate, now_datetime

from slcm.admission.clat import CANDIDATE, ROUND, check_verifier, get_settings

HEADERS = [
	"Date (DD-MM-YYYY)",
	"Start Time (HH:MM)",
	"End Time (HH:MM)",
	"Capacity",
	"Zoom Meeting Link",
	"Meeting ID",
	"Passcode",
	"Waiting Room On (Yes/No)",
	"Verifier (email, optional)",
	"Candidates Assigned",
]
# header words -> slot field (first match wins; lower-case, spaces and punctuation ignored)
HEADER_KEYS = (
	("date", "slot_date"),
	("start", "from_time"),
	("from", "from_time"),
	("end", "to_time"),
	("to time", "to_time"),
	("capacity", "capacity"),
	("link", "meeting_link"),
	("meeting id", "meeting_id"),
	("passcode", "passcode"),
	("password", "passcode"),
	("waiting", "waiting_room"),
	("verifier", "verifier"),
)
# office hours for new rows of the sheet: one hour per slot (8 interviews of about 5 minutes)
DAY_SLOTS = (
	("10:00", "11:00"),
	("11:00", "12:00"),
	("12:00", "13:00"),
	("14:00", "15:00"),
	("15:00", "16:00"),
	("16:00", "17:00"),
)
WAITING_STATUSES = ("Form Submitted", "Returned for Correction")
MAX_ROWS = 400
DATE_FORMATS = (
	"%d-%m-%Y",
	"%d/%m/%Y",
	"%d.%m.%Y",
	"%Y-%m-%d",
	"%d-%b-%Y",
	"%d %b %Y",
	"%d-%B-%Y",
	"%d %B %Y",
)


def max_per_slot() -> int:
	return cint(get_settings().get("interview_slot_capacity")) or 8


def _round(round_name: str, perm: str):
	if not isinstance(round_name, str) or not frappe.db.exists(ROUND, round_name):
		frappe.throw(_("CLAT Admission Round {0} not found.").format(round_name), frappe.DoesNotExistError)
	doc = frappe.get_doc(ROUND, round_name)
	doc.check_permission(perm)
	return doc


def waiting_count(round_name: str) -> int:
	"""Candidates of the round who need an interview slot (form submitted, no interview yet)."""
	return len(
		frappe.get_list(
			CANDIDATE,
			filters={
				"admission_round": round_name,
				"status": ["in", WAITING_STATUSES],
				"interview_date": ["is", "not set"],
			},
			pluck="name",
			limit_page_length=0,
		)
	)


def _assigned_counts(round_name: str) -> dict:
	rows = frappe.db.sql(
		"""select interview_date, interview_time, count(*) from `tabCLAT Admission Candidate`
		where admission_round=%s and interview_date is not null and status not in ('Withdrawn','Cancelled','Rejected')
		group by interview_date, interview_time""",
		round_name,
	)
	return {(str(d), t): c for d, t, c in rows}


def _hm(v) -> str:
	"""HH:MM of a Time value (a time, a timedelta from the database, or "9:00:00")."""
	if v in (None, ""):
		return ""
	h, m = [*str(v).split(":"), "0"][:2]
	return f"{int(h):02d}:{int(m):02d}"


def _label(from_time, to_time) -> str:
	return f"{_hm(from_time)} - {_hm(to_time)}"


def _usable(slot, now) -> bool:
	return (
		bool((slot.meeting_link or "").strip())
		and cint(slot.waiting_room)
		and get_datetime(f"{slot.slot_date} {slot.from_time}") > now
	)


def _candidate_names(candidates) -> list | None:
	"""The candidates ticked on the list (JSON list of names), or None for the whole round."""
	if not candidates:
		return None
	names = frappe.parse_json(candidates) if isinstance(candidates, str) else candidates
	if not isinstance(names, list) or not all(isinstance(n, str) for n in names) or len(names) > 5000:
		frappe.throw(_("Invalid candidate list."))
	return list(dict.fromkeys(names))


@frappe.whitelist(methods=["GET"])
def get_slot_overview(round_name: str, candidates: str | None = None) -> dict:
	"""Interview Slots tab: seats, waiting candidates and what blocks a slot from being used.

	With `candidates` (ticked on the list) it also counts how many of those are waiting."""
	doc = _round(round_name, "read")
	only = _candidate_names(candidates)
	cap = max_per_slot()
	now = now_datetime()
	counts = _assigned_counts(doc.name)
	out = {
		"max_per_slot": cap,
		"slots": len(doc.interview_slots),
		"usable": 0,
		"free_seats": 0,
		"no_link": 0,
		"no_waiting_room": 0,
		"past": 0,
		"waiting": waiting_count(doc.name),
	}
	for s in doc.interview_slots:
		if get_datetime(f"{s.slot_date} {s.from_time}") <= now:
			out["past"] += 1
		elif not (s.meeting_link or "").strip():
			out["no_link"] += 1
		elif not cint(s.waiting_room):
			out["no_waiting_room"] += 1
		else:
			out["usable"] += 1
			used = counts.get((str(s.slot_date), _label(s.from_time, s.to_time)), 0)
			out["free_seats"] += max(min(cint(s.capacity) or cap, cap) - used, 0)
	if only is not None:
		out["selected"] = len(only)
		out["selected_waiting"] = len(
			frappe.get_list(
				CANDIDATE,
				filters={
					"name": ["in", only],
					"admission_round": doc.name,
					"status": ["in", WAITING_STATUSES],
					"interview_date": ["is", "not set"],
				},
				pluck="name",
				limit_page_length=0,
			)
		)
	out["slots_needed"] = max(-(-(out["waiting"] - out["free_seats"]) // cap), 0)
	return out


@frappe.whitelist(methods=["GET"])
def download_slot_sheet(round_name: str):
	"""The round's slots plus new rows for everyone still waiting; links to be pasted from Zoom."""
	doc = _round(round_name, "read")
	from slcm.admission.clat.export import send_office_xlsx

	cap = max_per_slot()
	counts = _assigned_counts(doc.name)
	rows, taken = [HEADERS], set()
	for s in sorted(doc.interview_slots, key=lambda x: (str(x.slot_date), str(x.from_time))):
		taken.add((str(s.slot_date), _hm(s.from_time)))
		rows.append(
			[
				getdate(s.slot_date).strftime("%d-%m-%Y"),
				_hm(s.from_time),
				_hm(s.to_time),
				cint(s.capacity) or cap,
				s.meeting_link or "",
				s.meeting_id or "",
				s.passcode or "",
				"Yes" if cint(s.waiting_room) else "No",
				s.verifier or "",
				counts.get((str(s.slot_date), _label(s.from_time, s.to_time)), 0),
			]
		)

	needed = get_slot_overview(doc.name)["slots_needed"]
	start = max(
		getdate(doc.verification_from) if doc.verification_from else getdate(), add_days(getdate(), 1)
	)
	end = getdate(doc.verification_to) if doc.verification_to else add_days(start, 14)
	if getdate(end) < getdate(start):
		end = add_days(start, 13)  # the window is over (or set wrong): plan the next two weeks
	day = getdate(start)
	while needed > 0 and day <= getdate(end):
		if day.weekday() != 6:  # no Sunday slots
			for a, b in DAY_SLOTS:
				if needed <= 0:
					break
				if (str(day), a) in taken:
					continue
				rows.append([day.strftime("%d-%m-%Y"), a, b, cap, "", "", "", "Yes", "", 0])
				needed -= 1
		day = add_days(day, 1)
	send_office_xlsx(
		rows, f"interview_slots_{frappe.scrub(doc.name)[:60]}", sheet_title="Interview Slots", freeze_cols=3
	)


def _parse_date(v):
	if isinstance(v, datetime):
		return v.date()
	if isinstance(v, date):
		return v
	s = str(v or "").strip()
	for fmt in DATE_FORMATS:
		try:
			return datetime.strptime(s, fmt).date()
		except ValueError:
			continue
	return None


def _parse_time(v):
	if isinstance(v, datetime):
		return v.time().replace(second=0, microsecond=0)
	if isinstance(v, time):
		return v.replace(second=0, microsecond=0)
	if isinstance(v, timedelta):
		mins = int(v.total_seconds() // 60)
		return time(mins // 60 % 24, mins % 60)
	if isinstance(v, int | float) and 0 <= v < 1:  # Excel stores a time as a fraction of a day
		mins = round(v * 24 * 60)
		return time(mins // 60 % 24, mins % 60)
	m = re.match(r"^\s*(\d{1,2})(?:[:.](\d{2}))?(?::\d{2})?\s*([AaPp][Mm])?\s*$", str(v or ""))
	if not m:
		return None
	h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
	if ap == "pm" and h < 12:
		h += 12
	if ap == "am" and h == 12:
		h = 0
	return time(h, mi) if h < 24 and mi < 60 else None


def _yes(v) -> bool | None:
	s = str(v or "").strip().lower()
	if s in ("yes", "y", "true", "1", "on"):
		return True
	if s in ("no", "n", "false", "0", "off"):
		return False
	return None


def _colmap(header: list) -> dict:
	cols = {}
	for i, h in enumerate(header):
		norm = re.sub(r"[^a-z ]+", " ", str(h or "").lower())
		norm = re.sub(r"\s+", " ", norm).strip()
		for key, field in HEADER_KEYS:
			if key in norm and field not in cols:
				cols[field] = i
				break
	return cols


@frappe.whitelist(methods=["POST"])
def import_slot_sheet(round_name: str, file_url: str) -> dict:
	"""Add / update the round's interview slots from the Slot Sheet (all rows or none)."""
	doc = _round(round_name, "write")
	from slcm.admission.clat.importer import read_rows

	rows = read_rows(file_url)
	if not rows:
		frappe.throw(_("The file is empty."))
	cols = _colmap(rows[0])
	missing = [
		lbl
		for f, lbl in (
			("slot_date", "Date"),
			("from_time", "Start Time"),
			("to_time", "End Time"),
			("meeting_link", "Zoom Meeting Link"),
			("waiting_room", "Waiting Room On"),
		)
		if f not in cols
	]
	if missing:
		frappe.throw(
			_("The sheet is missing these columns: {0}. Download the Slot Sheet and fill that.").format(
				", ".join(missing)
			)
		)
	data = [(i + 2, r) for i, r in enumerate(rows[1:]) if any(c not in (None, "") for c in r)]
	if len(data) > MAX_ROWS:
		frappe.throw(_("At most {0} slots per sheet.").format(MAX_ROWS))

	cap = max_per_slot()
	counts = _assigned_counts(doc.name)
	existing = {(str(s.slot_date), _hm(s.from_time)): s for s in doc.interview_slots}
	cell = lambda r, f: r[cols[f]] if f in cols and cols[f] < len(r) else None  # noqa: E731

	errors, parsed, seen_keys, skipped = [], [], {}, 0
	for row_no, r in data:
		link = str(cell(r, "meeting_link") or "").strip()
		if not link:
			skipped += 1  # a planned row the office has not created a meeting for (yet)
			continue
		problems = []
		d, t1, t2 = (
			_parse_date(cell(r, "slot_date")),
			_parse_time(cell(r, "from_time")),
			_parse_time(cell(r, "to_time")),
		)
		if not d:
			problems.append(_("date must be DD-MM-YYYY"))
		if not t1 or not t2:
			problems.append(_("start and end time must be HH:MM"))
		elif (
			t2 <= t1
			or (datetime.combine(date.today(), t2) - datetime.combine(date.today(), t1)).seconds < 300
		):
			problems.append(_("end time must be at least 5 minutes after the start time"))
		raw_cap = cell(r, "capacity")
		capacity = cint(raw_cap) if raw_cap not in (None, "") else cap
		if not 1 <= capacity <= cap:
			problems.append(_("capacity must be 1 to {0}").format(cap))
		if not re.match(r"^https://\S+$", link) or len(link) > 500:
			problems.append(_("the meeting link must be the full https:// link from Zoom"))
		waiting = _yes(cell(r, "waiting_room"))
		if waiting is not True:
			problems.append(_("switch on the Waiting Room in Zoom and enter Yes"))
		verifier = str(cell(r, "verifier") or "").strip()
		if verifier:
			try:
				check_verifier(doc.programme_level, verifier)
			except frappe.ValidationError as e:
				frappe.clear_last_message()
				problems.append(frappe.utils.strip_html(str(e)))
		if d and t1:
			key = (str(d), t1.strftime("%H:%M"))
			if key in seen_keys:
				problems.append(_("same date and start time as row {0}").format(seen_keys[key]))
			seen_keys.setdefault(key, row_no)
			if d < getdate() and key not in existing:
				problems.append(_("the date has passed"))
			slot = existing.get(key)
			if slot:
				used = counts.get((str(slot.slot_date), _label(slot.from_time, slot.to_time)), 0)
				if used and (
					link != (slot.meeting_link or "").strip() or _hm(slot.to_time) != t2.strftime("%H:%M")
				):
					problems.append(
						_(
							"{0} candidates already have this slot's link and time by mail; change it on their records instead"
						).format(used)
					)
				if capacity < used:
					problems.append(
						_("capacity cannot be below the {0} candidates already assigned").format(used)
					)
		if problems:
			errors.append(_("Row {0}: {1}").format(row_no, "; ".join(problems)))
			continue
		parsed.append(
			{
				"slot_date": d,
				"from_time": t1.strftime("%H:%M:00"),
				"to_time": t2.strftime("%H:%M:00"),
				"capacity": capacity,
				"meeting_link": link,
				"meeting_id": str(cell(r, "meeting_id") or "").strip()[:140],
				"passcode": str(cell(r, "passcode") or "").strip()[:140],
				"waiting_room": 1,
				"verifier": verifier or None,
			}
		)

	if errors:
		shown = "".join(f"<li>{frappe.utils.escape_html(e)}</li>" for e in errors[:60])
		more = _("… and {0} more").format(len(errors) - 60) if len(errors) > 60 else ""
		frappe.throw(
			_("Nothing was saved. Correct these rows and upload again:") + f"<ul>{shown}</ul>{more}",
			title=_("Check the Slot Sheet"),
		)
	if not parsed:
		frappe.throw(
			_("No row has a meeting link yet. Paste the Zoom link of each meeting and upload again.")
		)

	added = updated = 0
	for values in parsed:
		slot = existing.get((str(values["slot_date"]), values["from_time"][:5]))
		if slot:
			slot.update(values)
			updated += 1
		else:
			doc.append("interview_slots", values)
			added += 1
	doc.interview_slots = sorted(doc.interview_slots, key=lambda s: (str(s.slot_date), str(s.from_time)))
	for i, s in enumerate(doc.interview_slots, start=1):
		s.idx = i
	doc.save()
	overview = get_slot_overview(doc.name)
	return {"added": added, "updated": updated, "skipped": skipped, **overview}


@frappe.whitelist(methods=["POST"])
def assign_round_slots(
	round_name: str,
	send_mail: int = 1,
	include_not_submitted: int = 0,
	reslot_missed: int = 0,
	candidates: str | list | None = None,
) -> dict:
	"""Candidates list → Interview Slots (Excel): the round's Assign & Email, same checks.

	`candidates` (the rows ticked on the list) limits it to those; ticked candidates that are not
	waiting for a slot, or belong to another round, are reported back and left alone."""
	doc = _round(round_name, "write")
	only = _candidate_names(candidates)
	if only is not None:
		waiting = len(doc._pending_for_slots(include_not_submitted, reslot_missed, only))
	result = doc.assign_interview_slots(
		send_mail=cint(send_mail),
		include_not_submitted=cint(include_not_submitted),
		reslot_missed=cint(reslot_missed),
		only=only,
	)
	if only is not None:
		result["selected"] = len(only)
		result["not_waiting"] = len(only) - waiting
	return result
