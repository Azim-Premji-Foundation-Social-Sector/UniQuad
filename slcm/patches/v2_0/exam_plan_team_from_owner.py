import frappe


def execute():
	"""Exam Planner Access (Examination Settings): give every existing Exam Plan
	a team made of its creator (Read & write, every programme), then switch
	"Show each exam plan only to its team" on the first time this runs. Safe to
	run twice and on empty sites."""
	if not frappe.db.table_exists("Exam Plan Member"):
		return

	for plan in frappe.get_all("Exam Plan", fields=["name", "owner"]):
		owner = plan.owner
		if not owner or owner in ("Administrator", "Guest"):
			continue
		user = frappe.db.get_value("User", owner, ["enabled", "user_type", "full_name"], as_dict=True)
		if not user or not user.enabled or user.user_type != "System User":
			continue
		team = frappe.get_all(
			"Exam Plan Member",
			filters={"parent": plan.name, "parenttype": "Exam Plan", "parentfield": "team"},
			pluck="user",
		)
		if owner in team:
			continue
		# a direct row insert: saving the plan would re-run its timetable checks
		frappe.get_doc({
			"doctype": "Exam Plan Member",
			"parent": plan.name, "parenttype": "Exam Plan", "parentfield": "team",
			"idx": len(team) + 1, "user": owner, "full_name": user.full_name, "access": "Read & write",
		}).db_insert()

	# rows from before Access existed keep full access
	frappe.db.sql(
		"update `tabExam Plan Member` set access = 'Read & write' where ifnull(access, '') = ''"
	)

	# only when the setting was never saved; a later "off" stays off
	if not frappe.db.sql(
		"select 1 from `tabSingles` where doctype = 'Examination Settings' and field = 'restrict_exam_plans_to_team'"
	):
		frappe.db.set_single_value("Examination Settings", "restrict_exam_plans_to_team", 1)
		frappe.db.set_single_value("Examination Settings", "exam_plan_team_editors", "Plan team")
