import frappe
from frappe.utils import flt
from slcm.admission.utils.scholarship_availability import update_scheme_usage


@frappe.whitelist(methods=["POST"])
def fix_scholarship_counts():
	"""
	Recalculates current_beneficiaries, utilized_budget on Scholarship Scheme
	based on Approved applications.
	"""
	# Resets every scheme's counters with raw SQL, so only scheme editors may run it.
	frappe.has_permission("Scholarship Scheme", "write", throw=True)
	# 1. Reset
	frappe.db.sql("UPDATE `tabScholarship Scheme` SET current_beneficiaries = 0, utilized_budget = 0")

	# 2. Re-apply
	apps = frappe.get_all("Scholarship Application", filters={"status": "Approved"}, fields=["name"])

	count = 0
	for app_name in apps:
		doc = frappe.get_doc("Scholarship Application", app_name.name)
		update_scheme_usage(doc.scholarship_scheme, doc.calculated_benefit)
		count += 1

	frappe.db.commit()
	return f"Recalculated {count} applications."
