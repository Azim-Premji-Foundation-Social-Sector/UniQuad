import frappe

TEXT_FIELDS = ("body_text", "applicant_body_text", "closing_text", "bank_details_text")
# Placeholders that put a computed length before the programme ("4-Year B.A. (Hons.)",
# "three years 3-Year LL.B. (Hons.)"), and what replaces them.
REPLACE = (
	("{{ programme_duration }} {{ programme }}", "{{ programme }}"),
	("{{ programme_title }}", "{{ programme }}"),
)


def execute():
	"""Fee certificate texts print the programme exactly as on the record
	(Student Master, or Applicant before admission)."""
	for row in frappe.get_all(
		"Fee Certificate Purpose Template",
		filters={"parent": "Fee Certificate Settings"},
		fields=["name", *TEXT_FIELDS],
	):
		changes = {field: _plain(row[field]) for field in TEXT_FIELDS if _plain(row[field]) != row[field]}
		if changes:
			frappe.db.set_value("Fee Certificate Purpose Template", row.name, changes, update_modified=False)
	frappe.clear_document_cache("Fee Certificate Settings", "Fee Certificate Settings")


def _plain(text):
	for old, new in REPLACE:
		text = text.replace(old, new) if text else text
	return text
