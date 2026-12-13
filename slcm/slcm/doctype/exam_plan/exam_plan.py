# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class ExamPlan(Document):
	def before_insert(self):
		self.add_creator_to_team()

	def validate(self):
		self.validate_team()
		# a team-only save (Exam Planner > Team) must not be blocked by timetable rows
		if self.flags.team_only:
			return
		self.validate_one_plan_per_term()
		self.fill_seat_capacity()
		self.validate_course_schedules()
		self.validate_course_schedules(reexam=True)

	def on_update(self):
		from slcm.slcm.utils import exam_plan_access as access

		access.clear_cache()   # team changes apply within the same request too

	def add_creator_to_team(self):
		user = frappe.session.user
		if user in ("Administrator", "Guest") or any(r.user == user for r in self.get("team") or []):
			return
		self.append("team", {"user": user, "access": "Read & write"})

	def validate_team(self):
		"""One row per person, only active desk users, a known access level and
		existing Programmes (one per line). Who may change the team:
		slcm.slcm.utils.exam_plan_access.can_edit_team."""
		from slcm.slcm.utils import exam_plan_access as access

		before = None if self.is_new() else self.get_doc_before_save()
		old_rows = (before.get("team") if before else []) or []
		old_users = {r.user for r in old_rows}
		seen, rows = set(), []
		for row in self.get("team") or []:
			if not row.user or row.user in seen:
				continue
			# only people being added are checked: a member disabled later must not block saving the plan
			if row.user not in old_users:
				user = frappe.db.get_value("User", row.user, ["enabled", "user_type"], as_dict=True)
				if not user or not user.enabled or user.user_type != "System User":
					frappe.throw(_("Team: {0} is not an active desk user.").format(frappe.bold(row.user)))
			row.access = row.access or access.READ_WRITE
			if row.access not in access.ACCESS_LEVELS:
				frappe.throw(_("Team: access for {0} must be Read & write or Read only.").format(frappe.bold(row.user)))
			programmes = access.parse_programmes(row.programmes)
			missing = [p for p in programmes if not frappe.db.exists("Programme", p)]
			if missing:
				frappe.throw(_("Team: {0} is not a Programme.").format(frappe.bold(", ".join(missing))))
			row.programmes = "\n".join(programmes)
			seen.add(row.user)
			rows.append(row)
		if len(rows) != len(self.get("team") or []):
			self.set("team", rows)
			for i, row in enumerate(self.team, 1):
				row.idx = i

		if self.is_new() or access.can_edit_team(self.name):
			return
		def key(r):
			return (r.user, r.access or access.READ_WRITE, "\n".join(access.parse_programmes(r.programmes)))

		if sorted(key(r) for r in old_rows) != sorted(key(r) for r in rows):
			frappe.throw(_("You can't change the team of this exam plan."), frappe.PermissionError)

	def fill_seat_capacity(self):
		for row in list(self.course_schedules) + list(self.get("reexam_schedules") or []):
			if row.venue and not row.seat_capacity:
				row.seat_capacity = frappe.db.get_value("Venue Master", row.venue, "capacity") or 0

	def validate_one_plan_per_term(self):
		if not self.term or frappe.db.get_single_value("Examination Settings", "allow_multiple_plans_per_term"):
			return
		other = frappe.db.get_value("Exam Plan", {"term": self.term, "name": ["!=", self.name]}, "name")
		if other:
			frappe.throw(
				_("{0} already has the Exam Plan {1}. Use that plan, or turn on "
				  "Examination Settings › Allow more than one Exam Plan per term.").format(
					frappe.bold(self.term), frappe.bold(other)
				)
			)

	def validate_course_schedules(self, reexam=False):
		"""Exam timetable rules (term dates, holidays, rooms shared with the class
		Time Table, seats, student clashes): see slcm.slcm.utils.exam_timetable.
		The re-exam timetable gets the same checks except the term dates."""
		from slcm.slcm.utils.exam_timetable import check_exam_schedule

		result = check_exam_schedule(self, reexam=reexam)
		if result["errors"]:
			frappe.throw(
				"<br>".join(_("Row {0} ({1}): {2}").format(e["row"], frappe.bold(e["course"]), e["message"]) for e in result["errors"]),
				title=_("Re-exam timetable") if reexam else _("Exam timetable"),
			)
		for w in result["warnings"]:
			frappe.msgprint(_("Row {0} ({1}): {2}").format(w["row"], w["course"], w["message"]), indicator="orange", alert=True)
