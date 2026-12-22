"""
Module Profiles and Role Profiles that SLCM ships (profiles/module_profile.json, role_profile.json).

They used to be fixtures. Frappe re-imports every fixture on every migrate, even an unchanged one, and
saving a Module / Role Profile queues "update all users" in the background after locking the profile
(a lock file the job removes). Without a worker the jobs wait, the locks stay, and the next migrate
stops at the first profile with DocumentLockedError. So this syncs them from after_migrate and saves a
profile only when it differs from the shipped JSON: a migrate with no change queues nothing.

Edit a profile in Desk, then write the JSON back with:
    bench --site slcm.local execute slcm.setup.profiles.sync.export
Apply the JSON by hand (migrate does it too):
    bench --site slcm.local execute slcm.setup.profiles.sync.sync
"""

import json
import os

import frappe
from frappe.core.doctype.data_import.data_import import export_json

FILES = {"Module Profile": "module_profile.json", "Role Profile": "role_profile.json"}
# not part of what a profile is: who / when, and a child row's place
META = {
	"name",
	"owner",
	"creation",
	"modified",
	"modified_by",
	"idx",
	"docstatus",
	"doctype",
	"parent",
	"parentfield",
	"parenttype",
}


def _path(doctype):
	return os.path.join(os.path.dirname(__file__), FILES[doctype])


def _load(doctype):
	with open(_path(doctype)) as f:
		return json.load(f)


def _child_tables(doctype):
	return [df.fieldname for df in frappe.get_meta(doctype).get_table_fields()]


def _rows(rows):
	"""A child table as a comparable value; row order does not matter."""
	out = []
	for r in rows or []:
		r = r.as_dict(no_default_fields=True) if hasattr(r, "as_dict") else r
		out.append(
			json.dumps(
				{k: v for k, v in r.items() if k not in META and v not in (None, "", 0)},
				sort_keys=True,
				default=str,
			)
		)
	return sorted(out)


def _differs(doc, data, tables):
	for key, value in data.items():
		if key in META:
			continue
		if key in tables:
			if _rows(doc.get(key)) != _rows(value):
				return True
		elif (doc.get(key) or None) != (value or None):
			return True
	return False


def sync():
	"""Create missing profiles and update changed ones; leave the rest alone."""
	for doctype in FILES:
		tables = _child_tables(doctype)
		for data in _load(doctype):
			try:
				if not frappe.db.exists(doctype, data["name"]):
					doc = frappe.get_doc({k: v for k, v in data.items() if k not in ("modified",)})
					doc.insert(ignore_permissions=True)  # shipped by the app on migrate, no user involved
					continue
				doc = frappe.get_doc(doctype, data["name"])
				if not _differs(doc, data, tables):
					continue
				for key, value in data.items():
					if key in META:
						continue
					if key in tables:
						doc.set(key, [{k: v for k, v in r.items() if k not in META} for r in value])
					else:
						doc.set(key, value)
				doc.save(ignore_permissions=True)  # shipped by the app on migrate, no user involved
			except frappe.DocumentLockedError:
				# the last change to this profile is still waiting for a worker: it is retried on the
				# next migrate (the JSON still differs), instead of stopping this one
				frappe.clear_last_message()
				print(
					f"{doctype} {data['name']}: still queued for a background worker; synced on the next migrate"
				)


def export():
	"""Write the shipped profiles back from this site (the names already in the JSON files)."""
	for doctype in FILES:
		names = [d["name"] for d in _load(doctype)]
		export_json(doctype, _path(doctype), filters=[["name", "in", names]], order_by="creation asc")
