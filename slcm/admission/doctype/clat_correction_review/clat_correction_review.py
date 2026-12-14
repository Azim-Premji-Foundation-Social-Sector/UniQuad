# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class CLATCorrectionReview(Document):
	"""Audit trail of the second check: one row per document a verifier asked the candidate to
	correct, with the reviewer's decision. Rows are only ever added (see the candidate controller)."""

	pass
