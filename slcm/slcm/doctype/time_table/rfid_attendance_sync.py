# Copyright (c) 2026, Nishanth and contributors
# For license information, please see license.txt

"""Sync Attendance from RFID: one Time Table session's attendance, built from the RFID SQL Punch Log.

A student is Present when a punch from a reader mapped to the session's venue (RFID Device Room Mapping
on that date) falls between the chosen start and end time. Every other roster student is Absent. A punch
belongs to a student when its Emp Code is their Registration ID, or its Student link already points to them.

preview_rfid_attendance changes nothing. sync_rfid_attendance writes Student Attendance against the
session's Attendance Session (created from the Time Table when missing). Excused / OD records are kept.
Like the other RFID reconciliation tools, the sync ignores the attendance lock: it is a system sync from
taps, not a faculty edit, and only AAD / Programme Chair / System Manager can run it.
"""

import frappe
from frappe import _
from frappe.utils import add_to_date, flt, format_time, get_datetime, now_datetime

from slcm.permissions import AAD_ROLES
from slcm.slcm.doctype.rfid_device_room_mapping.rfid_device_room_mapping import get_devices_for_venue

SYNC_ROLES = ("System Manager", "slcm_Programme Chair", *AAD_ROLES)
KEPT_STATUSES = ("Excused", "OD")


@frappe.whitelist(methods=["GET"])
def get_sync_defaults(time_table: str) -> dict:
	"""Window the dialog starts with: the session start plus the RFID active window, capped at the end."""
	frappe.only_for(SYNC_ROLES)
	tt = frappe.get_doc("Time Table", time_table)
	tt.check_permission("read")
	minutes = frappe.db.get_single_value("Attendance Settings", "rfid_active_window_minutes") or 10
	start = get_datetime(f"{tt.schedule_date} {tt.from_time}")
	end = min(add_to_date(start, minutes=minutes), get_datetime(f"{tt.schedule_date} {tt.to_time}"))
	return {"from_time": start.strftime("%H:%M:%S"), "to_time": end.strftime("%H:%M:%S"), "minutes": minutes}


@frappe.whitelist(methods=["GET"])
def preview_rfid_attendance(time_table: str, from_time: str, to_time: str) -> dict:
	return RFIDAttendanceSync(time_table, from_time, to_time).preview()


@frappe.whitelist(methods=["POST"])
def sync_rfid_attendance(time_table: str, from_time: str, to_time: str) -> dict:
	return RFIDAttendanceSync(time_table, from_time, to_time).sync()


class RFIDAttendanceSync:
	def __init__(self, time_table, from_time, to_time):
		frappe.only_for(SYNC_ROLES)
		self.tt = frappe.get_doc("Time Table", time_table)
		self.tt.check_permission("read")
		self.start = get_datetime(f"{self.tt.schedule_date} {from_time}")
		self.end = get_datetime(f"{self.tt.schedule_date} {to_time}")
		self.validate()

	def preview(self):
		rows = self.rows()
		return {
			"rows": rows,
			"present": _count(rows, "status", "Present"),
			"absent": _count(rows, "status", "Absent"),
			"changes": _count(rows, "action", "create") + _count(rows, "action", "update"),
			"kept": _count(rows, "action", "keep"),
			"readers": self.readers(),
			"other_taps": self.other_taps,
			"session": self.session_name(),
		}

	def sync(self):
		rows = self.rows()
		session = self.session_name() or self.create_session()
		hours = flt(frappe.db.get_value("Attendance Session", session, "duration_hours")) or 1.0
		remark = _("Synced from RFID punches between {0} and {1}").format(
			format_time(self.start.time()), format_time(self.end.time())
		)
		done = {"create": 0, "update": 0}
		for row in rows:
			if row["action"] in done:
				self.save_attendance(row, session, hours, remark)
				done[row["action"]] += 1
		return {"session": session, "created": done["create"], "updated": done["update"],
		        "present": _count(rows, "status", "Present"), "total": len(rows)}

	# ── checks ────────────────────────────────────────────────────────────────────────────────────

	def validate(self):
		tt = self.tt
		if tt.is_cancelled or tt.status == "Cancelled":
			frappe.throw(_("This session is cancelled."))
		if not tt.venue:
			frappe.throw(_("Set a Venue on this Time Table entry first: taps are read from the readers mapped to it."))
		session_start = get_datetime(f"{tt.schedule_date} {tt.from_time}")
		session_end = get_datetime(f"{tt.schedule_date} {tt.to_time}")
		if self.start >= self.end:
			frappe.throw(_("The start time must be before the end time."))
		if self.start < session_start or self.end > session_end:
			frappe.throw(_("Choose times within the session, {0} to {1}.").format(
				format_time(tt.from_time), format_time(tt.to_time)))
		if self.end > now_datetime():
			frappe.throw(_("The end time has not passed yet. Sync after {0}.").format(format_time(self.end.time())))
		if not self.devices():
			frappe.throw(_("No RFID reader is mapped to venue {0} on {1}. Map one in RFID Device Room Mapping.").format(
				frappe.bold(tt.venue), frappe.format(tt.schedule_date, {"fieldtype": "Date"})))

	# ── preview rows ──────────────────────────────────────────────────────────────────────────────

	def rows(self):
		roster = self.roster()
		if not roster:
			frappe.throw(_("This session's class has no enrolled students."))
		taps = self.taps_by_student(roster)
		existing = self.existing_records()
		rows = []
		for st in roster:
			got = taps.get(st.student) or []
			current = existing.get(st.student)
			status = "Present" if got else "Absent"
			rows.append({
				"student": st.student,
				"student_id": st.student_id,
				"student_name": st.student_name,
				"class_name": st.get("class_name") or self.tt.class_name,
				"status": status,
				"first_tap": got[0].punch_time if got else None,
				"last_tap": got[-1].punch_time if got else None,
				"taps": len(got),
				"reader": got[0].terminal_alias or got[0].terminal_id if got else None,
				"current": current.status if current else None,
				"record": current.name if current else None,
				"action": _action(current, status),
			})
		return rows

	def roster(self):
		from slcm.slcm.doctype.classes.class_time_table import _class_roster
		from slcm.slcm.doctype.time_table.combined_class import combined_roster, session_class_names

		class_names = session_class_names(self.tt)
		if len(class_names) > 1:
			return combined_roster(class_names)
		return _class_roster(class_names[0]) if class_names else []

	def taps_by_student(self, roster):
		"""Punches in the window on the venue's readers, grouped by roster student, in time order."""
		by_reg_id = {st.student_id: st.student for st in roster if st.student_id}
		on_roster = {st.student for st in roster}
		taps, self.other_taps = {}, 0
		for p in self.punches():
			student = p.student if p.student in on_roster else by_reg_id.get(p.emp_code)
			if student:
				taps.setdefault(student, []).append(p)
			else:
				self.other_taps += 1
		return taps

	def punches(self):
		return frappe.get_all(
			"RFID SQL Punch Log",
			filters={
				"punch_date": self.tt.schedule_date,  # indexed; punch_time narrows it to the window
				"punch_time": ["between", [self.start, self.end]],
				"terminal_id": ["in", self.devices()],
			},
			fields=["emp_code", "student", "punch_time", "terminal_id", "terminal_alias"],
			order_by="punch_time asc",
		)

	def existing_records(self):
		session = self.session_name()
		filters = {"attendance_session": session} if session else {"class_schedule": self.tt.name}
		filters["docstatus"] = ["<", 2]
		rows = frappe.get_all("Student Attendance", filters=filters, fields=["name", "student", "status"])
		return {r.student: r for r in rows}

	def devices(self):
		if not hasattr(self, "_devices"):
			self._devices = get_devices_for_venue(self.tt.venue, self.tt.schedule_date)
		return self._devices

	def readers(self):
		rows = frappe.get_all("RFID Device", filters={"name": ["in", self.devices()]}, fields=["name", "location"])
		return [{"device": r.name, "location": r.location} for r in rows]

	def session_name(self):
		# Match the date too: a rescheduled entry can keep its old session (dated the old day) linked.
		filters = {"class_schedule": self.tt.name, "session_date": self.tt.schedule_date, "docstatus": ["<", 2]}
		return frappe.db.get_value("Attendance Session", filters, "name", order_by="creation desc")

	# ── writes ────────────────────────────────────────────────────────────────────────────────────

	def create_session(self):
		# Status flips to Conducted once its Student Attendance exists (Attendance Session.update_attendance_summary)
		self.tt.create_attendance_session()
		return self.session_name()

	def save_attendance(self, row, session, hours, remark):
		doc = frappe.get_doc("Student Attendance", row["record"]) if row["record"] else frappe.new_doc("Student Attendance")
		doc.update({
			"student": row["student"],
			"attendance_session": session,
			"class_schedule": self.tt.name,
			"class_name": doc.class_name or row["class_name"],
			"based_on": doc.based_on or ("Combined Class" if self.tt.based_on == "Combined Class" else "Time Table"),
			"attendance_date": self.tt.schedule_date,
			"date": self.tt.schedule_date,
			"status": row["status"],
			"source": "RFID",
			"session_type": doc.session_type or "Lecture",
			"hours_counted": hours if row["status"] == "Present" else 0,
			"in_time": row["first_tap"],
			"out_time": row["last_tap"],
			"remarks": remark,
		})
		doc.flags.ignore_attendance_lock = True  # system sync from taps, see module docstring
		doc.save(ignore_permissions=True)


def _action(current, status):
	if not current:
		return "create"
	if current.status in KEPT_STATUSES:
		return "keep"
	return "unchanged" if current.status == status else "update"


def _count(rows, key, value):
	return sum(1 for r in rows if r[key] == value)
