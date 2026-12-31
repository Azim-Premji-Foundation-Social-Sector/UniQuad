# Copyright (c) 2025, Nishanth and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

# Roles that verify / lock placement profiles. Hardcoded on purpose: students hold write on their own
# profile (slcm_Student DocPerm + student_scope), so the permission table alone can't stop a student
# from marking their own profile Verified.
VERIFIER_ROLES = {"slcm_Placement Officer", "System Manager", "Administrator"}
VERIFIER_FIELDS = ("profile_status", "verified_by")


class StudentPlacementProfile(Document):
	def validate(self):
		self._protect_verification()

	def _protect_verification(self):
		if VERIFIER_ROLES & set(frappe.get_roles()):
			return
		if self.is_new():
			self.profile_status = "Draft"
			self.verified_by = None
			return
		saved = frappe.db.get_value(self.doctype, self.name, VERIFIER_FIELDS, as_dict=True) or {}
		if any((self.get(f) or None) != (saved.get(f) or None) for f in VERIFIER_FIELDS):
			frappe.throw(_("Only the Placement Cell can verify or lock a placement profile."), frappe.PermissionError)
		if saved.get("profile_status") == "Locked":
			frappe.throw(_("Your placement profile is locked: please ask the Placement Cell to change it."), frappe.PermissionError)
