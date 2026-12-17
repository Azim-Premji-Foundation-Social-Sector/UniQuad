# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Audit trail of CLAT candidate documents: an uploaded file is never removed while the
candidate exists. A re-upload is stored next to the earlier file, which moves to the
candidate's Earlier Uploads table (CLATAdmissionCandidate._keep_replaced_files).

Deleting the candidate itself (needs Delete permission) still removes its files.
"""

import frappe
from frappe import _

from slcm.admission.clat import CANDIDATE


def candidate_file_urls(candidate_name: str) -> set[str]:
	"""Every document file of the candidate: current uploads and earlier versions."""
	urls = set(
		frappe.get_all(
			"CLAT Candidate Document",
			filters={"parenttype": CANDIDATE, "parent": candidate_name, "file": ["is", "set"]},
			pluck="file",
		)
	)
	urls.update(
		frappe.get_all(
			"CLAT Document Version",
			filters={"parenttype": CANDIDATE, "parent": candidate_name, "file": ["is", "set"]},
			pluck="file",
		)
	)
	urls.update(
		frappe.get_all(
			"CLAT Undertaking Response",
			filters={"parenttype": CANDIDATE, "parent": candidate_name, "signed_file": ["is", "set"]},
			pluck="signed_file",
		)
	)
	xii = frappe.db.get_value(CANDIDATE, candidate_name, "class_xii_final_marksheet")
	if xii:
		urls.add(xii)
	return urls


def child_file_urls(doc) -> set[str]:
	"""Private file URLs in the Attach fields of the record's child tables."""
	urls = set()
	for table in doc.meta.get_table_fields():
		child_meta = frappe.get_meta(table.options)
		attach = [df.fieldname for df in child_meta.fields if df.fieldtype in ("Attach", "Attach Image")]
		for row in doc.get(table.fieldname) or []:
			urls.update(row.get(f) for f in attach if (row.get(f) or "").startswith("/private/files/"))
	return urls


def attach_child_files(doc, owner_only: bool = True) -> int:
	"""Attach to the record the files uploaded into its child-table rows.

	Frappe attaches an uploaded file only for Attach fields on the record itself. A file put in a child
	row (a document row in the staff app's form) stays unattached, and a private unattached file opens
	only for the person who uploaded it: everyone else gets 403. Like Frappe, only an unattached file
	of the person saving is attached (owner_only); the data patch passes False. A file already attached
	elsewhere is never moved, and no copy is made: a pasted URL gives no access to another's file."""
	attached = 0
	for url in child_file_urls(doc):
		if frappe.db.exists(
			"File", {"file_url": url, "attached_to_doctype": doc.doctype, "attached_to_name": doc.name}
		):
			continue
		filters = {"file_url": url, "attached_to_doctype": ("is", "not set"), "is_folder": 0}
		if owner_only:
			filters["owner"] = frappe.session.user
		name = frappe.db.get_value("File", filters, "name")
		if name:
			frappe.db.set_value(
				"File",
				name,
				{"attached_to_doctype": doc.doctype, "attached_to_name": doc.name, "is_private": 1},
				update_modified=False,
			)
			attached += 1
	return attached


def protect_candidate_files(doc, method=None):
	"""File.on_trash: refuse to delete a document file of an existing CLAT candidate."""
	if doc.attached_to_doctype != CANDIDATE or not doc.attached_to_name or not doc.file_url:
		return
	# the candidate is being deleted (its row is already gone): its files go with it
	if not frappe.db.exists(CANDIDATE, doc.attached_to_name):
		return
	if doc.file_url in candidate_file_urls(doc.attached_to_name):
		frappe.throw(
			_(
				"{0} is a document of CLAT candidate {1} and is kept for the audit trail. "
				"To change it, upload the new file: the earlier one is kept under Earlier Uploads."
			).format(frappe.bold(doc.file_name or doc.file_url), doc.attached_to_name),
			title=_("Document kept"),
		)
