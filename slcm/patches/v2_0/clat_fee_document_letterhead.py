"""Fee documents in Finance's look: fill the letterhead and footer images in CLAT Admission Settings
from the images shipped with the app (slcm/public/images/clat), unless the office already set them.
The signature is uploaded by the office. Safe to run twice."""

import frappe

SETTINGS = "CLAT Admission Settings"
IMAGES = {
	"fee_doc_letterhead": "nlsiu_letterhead.png",
	"fee_doc_footer": "nlsiu_footer.png",
}


def execute():
	frappe.reload_doc("admission", "doctype", "clat_admission_settings")
	for field, fname in IMAGES.items():
		if frappe.db.get_single_value(SETTINGS, field):
			continue
		path = frappe.get_app_path("slcm", "public", "images", "clat", fname)
		with open(path, "rb") as fh:
			content = fh.read()
		f = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"clat_{fname}",
				"attached_to_doctype": SETTINGS,
				"attached_to_name": SETTINGS,
				"attached_to_field": field,
				"is_private": 0,  # institutional letterhead, as on the University website
				"content": content,
			}
		).insert(ignore_permissions=True)  # setup: runs from a patch
		frappe.db.set_single_value(SETTINGS, field, f.file_url)
