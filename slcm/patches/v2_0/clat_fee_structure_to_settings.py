"""The CLAT fee table moved from each round to CLAT Admission Settings (one fee structure per
programme, plus the payment gateway). Copy the latest round's rows of each programme into Settings
when its table there is still empty. Candidates keep their stored fees. Safe to run twice."""

import frappe

ROUND = "CLAT Admission Round"
SETTINGS = "CLAT Admission Settings"
FEE = "CLAT Round Fee"
TARGET = {"UG": "fee_structure_ug", "PG": "fee_structure_pg"}
FEE_FIELDS = (
	"fee_category",
	"admission_fee",
	"tuition_fee",
	"housing_fee",
	"refundable_deposit",
	"total_fee",
	"counselling_registration_fee",
	"confirmation_fee",
	"net_payable",
)


def execute():
	if not frappe.db.table_exists(ROUND) or not frappe.db.table_exists(FEE):
		return
	frappe.reload_doc("admission", "doctype", "clat_round_fee")
	frappe.reload_doc("admission", "doctype", "clat_admission_settings")
	rounds = frappe.get_all(
		ROUND, fields=["name", "programme_level"], order_by="clat_year desc, creation desc"
	)
	for level, field in TARGET.items():
		if frappe.db.exists(FEE, {"parenttype": SETTINGS, "parentfield": field}):
			continue
		for r in rounds:
			if ("PG" if r.programme_level == "PG" else "UG") != level:
				continue
			rows = frappe.get_all(
				FEE,
				filters={"parenttype": ROUND, "parent": r.name, "parentfield": "fees"},
				fields=list(FEE_FIELDS),
				order_by="idx asc",
			)
			if not rows:
				continue
			for i, row in enumerate(rows, start=1):
				frappe.get_doc(
					{
						"doctype": FEE,
						"parenttype": SETTINGS,
						"parent": SETTINGS,
						"parentfield": field,
						"idx": i,
						**row,
					}
				).db_insert()
			break

	# the round's payment gateway (column kept in the table after the field was removed);
	# a site that never had that column gets the field's default
	if not frappe.db.get_single_value(SETTINGS, "payment_gateway"):
		gateway = None
		if frappe.db.has_column(ROUND, "payment_gateway"):
			gateway = frappe.db.get_value(
				ROUND, {"payment_gateway": ["is", "set"]}, "payment_gateway", order_by="creation desc"
			)
		frappe.db.set_single_value(SETTINGS, "payment_gateway", gateway or "Razorpay")
	frappe.clear_cache(doctype=SETTINGS)
