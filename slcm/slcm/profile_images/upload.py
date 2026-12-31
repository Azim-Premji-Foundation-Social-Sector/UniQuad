# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Upload profile images named by ID (public/js/profile_images/upload.js).

Each photo goes through Frappe's upload_file with method=upload_profile_image,
so the size limit, image optimizing and the write-permission check on the
record are Frappe's own.
"""

import os
from mimetypes import guess_type

import frappe
from frappe import _
from frappe.core.doctype.file.utils import get_content_hash

from slcm.slcm.profile_images.profiles import Profile, get_profile, id_key

IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp")


@frappe.whitelist(methods=["GET"])
def match_photos(doctype: str, file_names: str | list) -> list:
	"""The record each file name belongs to. status: new (no photo yet),
	replace (has one), not_found, or ambiguous (several records share the ID)."""
	profile = get_profile(doctype)
	frappe.has_permission(doctype, "write", throw=True)
	names = frappe.parse_json(file_names) if isinstance(file_names, str) else file_names
	keys = {name: id_key(os.path.splitext(name)[0]) for name in names or []}
	records = _records_by_key(profile, set(keys.values()))
	return [_match_row(profile, name, key, records.get(key, [])) for name, key in keys.items()]


@frappe.whitelist(methods=["POST"])
def upload_profile_image() -> dict:
	"""upload_file's `method` (doctype, docname = the record): save the uploaded
	image as a private file and make it the record's profile image."""
	profile = get_profile(frappe.form_dict.doctype)
	doc = frappe.get_doc(profile.doctype, frappe.form_dict.docname)
	doc.check_permission("write")
	content = frappe.local.uploaded_file
	filename = frappe.local.uploaded_filename or ""
	if not content:
		frappe.throw(_("No file was received."))
	if guess_type(filename)[0] not in IMAGE_TYPES:
		frappe.throw(_("{0} is not a JPG, PNG or WebP image.").format(filename))

	file_url = _attached_photo(profile, doc.name, content) or _save_photo(
		profile, doc.name, filename, content
	)
	# Only the photo changes: db_set, not save(), so an older record's unrelated
	# missing fields or workflow rules can't block it
	doc.db_set(profile.photo_field, file_url, notify=True)
	return {"record": doc.name, "file_url": file_url}


def _match_row(profile: Profile, file_name, key, found):
	row = {"file_name": file_name, "record_id": key}
	if not found:
		return {**row, "status": "not_found"}
	if len(found) > 1:
		return {**row, "status": "ambiguous", "records": [r.name for r in found]}
	r = found[0]
	return {
		**row,
		"status": "replace" if r.get(profile.photo_field) else "new",
		"record": r.name,
		"record_id": r.get(profile.id_field),
		"record_name": r.get(profile.name_field),
	}


def _records_by_key(profile: Profile, keys):
	"""Records whose ID matches one of the keys, by key."""
	if not keys:
		return {}
	# A key "LLB-2543-2019" may be the ID "LLB/2543/2019"
	candidates = list(keys | {k.replace("-", "/") for k in keys})
	out = {}
	for r in frappe.get_list(
		profile.doctype,
		filters={profile.id_field: ["in", candidates]},
		fields=["name", profile.id_field, profile.name_field, profile.photo_field],
		limit_page_length=0,
	):
		out.setdefault(id_key(r.get(profile.id_field)), []).append(r)
	return out


def _attached_photo(profile: Profile, name, content):
	"""URL of this same photo if it is already attached to the record, so
	uploading a folder again adds no duplicate files."""
	return frappe.db.get_value(
		"File",
		{
			"attached_to_doctype": profile.doctype,
			"attached_to_name": name,
			"attached_to_field": profile.photo_field,
			"content_hash": get_content_hash(content),
		},
		"file_url",
	)


def _save_photo(profile: Profile, name, filename, content):
	file = frappe.get_doc(
		{
			"doctype": "File",
			"attached_to_doctype": profile.doctype,
			"attached_to_name": name,
			"attached_to_field": profile.photo_field,
			"file_name": filename,
			"is_private": 1,
			"content": content,
		}
	).save()
	return file.file_url
