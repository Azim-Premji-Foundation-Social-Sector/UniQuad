# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Student Master list → Action → Upload Photos (public/js/student_photo_upload.js).

Photos are named by Student ID (registration_id): A25001.jpg. A file name can't
hold "/", so "-" stands for it (LLB-2543-2019.jpg is LLB/2543/2019); case is
ignored. Each photo goes through Frappe's upload_file with
method=upload_student_photo, so the size limit and image optimizing are
Frappe's own.
"""

import os
from mimetypes import guess_type

import frappe
from frappe import _
from frappe.core.doctype.file.utils import get_content_hash

DOCTYPE = "Student Master"
PHOTO_FIELD = "passport_size_photo"
IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp")


@frappe.whitelist(methods=["GET"])
def match_photos(file_names: str | list) -> list:
	"""The student each file name belongs to. status: new (no photo yet),
	replace (has one), not_found, or ambiguous (several students share the ID)."""
	frappe.has_permission(DOCTYPE, "write", throw=True)
	names = frappe.parse_json(file_names) if isinstance(file_names, str) else file_names
	keys = {name: _id_key(os.path.splitext(name)[0]) for name in names or []}
	students = _students_by_key(set(keys.values()))
	return [_match_row(name, key, students.get(key, [])) for name, key in keys.items()]


@frappe.whitelist(methods=["POST"])
def upload_student_photo() -> dict:
	"""upload_file's `method` (docname = the student): save the uploaded image
	as a private file and make it the student's Passport size photo."""
	doc = frappe.get_doc(DOCTYPE, frappe.form_dict.docname)
	doc.check_permission("write")
	content = frappe.local.uploaded_file
	filename = frappe.local.uploaded_filename or ""
	if not content:
		frappe.throw(_("No file was received."))
	if guess_type(filename)[0] not in IMAGE_TYPES:
		frappe.throw(_("{0} is not a JPG, PNG or WebP image.").format(filename))

	file_url = _attached_photo(doc.name, content) or _save_photo(doc.name, filename, content)
	# Only the photo changes: db_set, not save(), so an older record's unrelated
	# missing fields or workflow rules can't block it
	doc.db_set(PHOTO_FIELD, file_url, notify=True)
	return {"student": doc.name, "file_url": file_url}


def _attached_photo(student, content):
	"""URL of this same photo if it is already attached to the student, so
	uploading a folder again adds no duplicate files."""
	return frappe.db.get_value(
		"File",
		{
			"attached_to_doctype": DOCTYPE,
			"attached_to_name": student,
			"attached_to_field": PHOTO_FIELD,
			"content_hash": get_content_hash(content),
		},
		"file_url",
	)


def _save_photo(student, filename, content):
	file = frappe.get_doc(
		{
			"doctype": "File",
			"attached_to_doctype": DOCTYPE,
			"attached_to_name": student,
			"attached_to_field": PHOTO_FIELD,
			"file_name": filename,
			"is_private": 1,
			"content": content,
		}
	).save()
	return file.file_url


def _match_row(file_name, key, found):
	row = {"file_name": file_name, "student_id": key}
	if not found:
		return {**row, "status": "not_found"}
	if len(found) > 1:
		return {**row, "status": "ambiguous", "students": [s.name for s in found]}
	s = found[0]
	return {
		**row,
		"status": "replace" if s.get(PHOTO_FIELD) else "new",
		"student": s.name,
		"student_id": s.registration_id,
		"student_name": s.first_name,
	}


def _students_by_key(keys):
	"""Students whose Student ID matches one of the keys, by key."""
	if not keys:
		return {}
	# A key "LLB-2543-2019" may be the ID "LLB/2543/2019"
	candidates = list(keys | {k.replace("-", "/") for k in keys})
	out = {}
	for s in frappe.get_list(
		DOCTYPE,
		filters={"registration_id": ["in", candidates]},
		fields=["name", "registration_id", "first_name", PHOTO_FIELD],
		limit_page_length=0,
	):
		out.setdefault(_id_key(s.registration_id), []).append(s)
	return out


def _id_key(value):
	return (value or "").strip().upper().replace("/", "-")
