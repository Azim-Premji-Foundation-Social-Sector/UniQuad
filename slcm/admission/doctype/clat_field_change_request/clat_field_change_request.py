# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from slcm.admission.clat import CONSORTIUM_FORM_FIELDS


class CLATFieldChangeRequest(Document):
	# Created from the candidate portal and decided in the office app
	# (slcm.admission.clat.field_changes); the rules are checked here too.
	def validate(self):
		if self.field_name not in CONSORTIUM_FORM_FIELDS:
			frappe.throw(_("This field can't be requested for a change."))
		if self.status == "Rejected" and not (self.decision_note or "").strip():
			frappe.throw(_("Give the candidate a reason for rejecting the request."))
		if self.status == "Pending" and frappe.db.exists(
			self.doctype,
			{
				"candidate": self.candidate,
				"field_name": self.field_name,
				"status": "Pending",
				"name": ("!=", self.name or ""),
			},
		):
			frappe.throw(_("A request for this field is already waiting for a decision."))
