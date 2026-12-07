import frappe

REPORT_NAME = "Fee Payment Zoho Journal Upload"


def execute():
	"""Reset auto-enabled Prepared Report and keep Prepared Report Automation disabled."""
	if not frappe.db.exists("Report", REPORT_NAME):
		return

	frappe.db.set_value(
		"Report",
		REPORT_NAME,
		{
			"prepared_report": 0,
			"disable_prepared_report_automation": 1,
		},
		update_modified=False,
	)
	frappe.clear_document_cache("Report", REPORT_NAME)
