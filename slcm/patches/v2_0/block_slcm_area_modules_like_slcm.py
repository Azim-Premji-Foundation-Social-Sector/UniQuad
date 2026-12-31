"""Keep module access unchanged after SLCM's navigation moved into area modules.

The workspaces and sidebars of Programme Management, Attendance, Examinations, Faculty
Management, Student Services, Fees Management, Campus Support and Master used to sit in module
SLCM, and now each sits in a module of its own (see `code_only_modules` in hooks.py). A Module
Profile or a User that blocked SLCM hid all of them. Without this patch they would see the new
area modules on the dock, because a block is per module. So every area module is blocked
wherever SLCM is blocked.

Rows are inserted directly rather than by saving the parent. Saving a Module Profile locks it
and queues a job to update its users; the fixture import later in the same migrate then saves
that profile again and fails with DocumentLockedError. A User's own rows are written here too,
so the result does not depend on that job.

Only adds rows that are missing. Safe to run twice and on sites with none.
"""

import frappe

from slcm.hooks import _SLCM_AREA_MODULES


def execute():
	areas = [m for m in _SLCM_AREA_MODULES if frappe.db.exists("Module Def", m)]
	if not areas:
		return

	blockers = frappe.get_all(
		"Block Module",
		filters={"module": "SLCM", "parenttype": ["in", ["Module Profile", "User"]]},
		fields=["parenttype", "parent", "parentfield"],
		distinct=True,
	)

	for blocker in blockers:
		rows = frappe.get_all(
			"Block Module",
			filters={"parenttype": blocker.parenttype, "parent": blocker.parent},
			fields=["module", "idx"],
		)
		blocked = {row.module for row in rows}
		idx = max((row.idx or 0 for row in rows), default=0)

		for module in areas:
			if module in blocked:
				continue
			idx += 1
			frappe.get_doc(
				{
					"doctype": "Block Module",
					"parenttype": blocker.parenttype,
					"parent": blocker.parent,
					"parentfield": blocker.parentfield or "block_modules",
					"module": module,
					"idx": idx,
				}
			).db_insert()

		if blocker.parenttype == "User":
			frappe.clear_cache(user=blocker.parent)
