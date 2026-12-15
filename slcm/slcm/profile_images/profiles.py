# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

from dataclasses import dataclass

import frappe
from frappe import _


@dataclass(frozen=True)
class Profile:
	"""Where a DocType keeps the ID that names a photo, and the photo itself."""

	doctype: str
	id_field: str
	photo_field: str
	name_field: str
	noun: str

	@property
	def id_label(self):
		return _("{0} ID").format(self.noun)

	@property
	def folder_name(self):
		return f"{self.noun} Profile Images"


PROFILES = {
	p.doctype: p
	for p in (
		Profile("Student Master", "registration_id", "passport_size_photo", "first_name", "Student"),
		Profile("Faculty", "faculty_id", "photo", "first_name", "Faculty"),
	)
}


def get_profile(doctype: str) -> Profile:
	profile = PROFILES.get(doctype)
	if not profile:
		frappe.throw(_("Profile images are not available for {0}.").format(doctype))
	return profile


def id_key(value):
	"""An ID as it can appear in a file name: a name can't hold "/", so "-"
	stands for it (LLB-2543-2019 is LLB/2543/2019); case is ignored."""
	return (value or "").strip().upper().replace("/", "-")
