# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class CLATPortalSession(Document):
	"""A candidate's CLAT portal login (slcm.admission.clat.portal). The row is named by the SHA-256 of
	the session token, never the token itself, so the table cannot be used to log in. The cache holds
	the same session for fast checks; this row keeps it alive when the cache is emptied (bench build,
	a Redis restart). The limits are in CLAT Admission Settings (Candidate portal login)."""
