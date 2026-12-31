import frappe

DEFAULTS = {
	"app_name": "CLAT Admissions",
	"brand_color": "#920C24",
	"body_font": "Merriweather",
	"heading_font": "Merriweather",
}


def execute():
	"""Settings → Appearance: fill the office app's look on sites that never saved it (a new field's
	default isn't stored on an existing Single). Values already set are kept."""
	frappe.reload_doc("admission", "doctype", "clat_admission_settings")
	for field, value in DEFAULTS.items():
		if not frappe.db.get_single_value("CLAT Admission Settings", field):
			frappe.db.set_single_value("CLAT Admission Settings", field, value)
