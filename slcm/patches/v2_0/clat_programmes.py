"""CLAT programmes became records (CLAT Programme) instead of the fixed BA LLB / LLM pairs of CLAT
Admission Settings. Creates BA LLB and LLM (when missing) from the settings' per-programme values: fee
structure, Admission Form / Provisional Acceptance / University Fee mails, fee details and financial aid
form links. Links every round and candidate to its programme, then removes the old settings values
(including the unused, hidden verifier lists; verifier teams are on each round). Values already on a
programme are kept. Safe to run twice and on sites with no CLAT data."""

import frappe

SETTINGS = "CLAT Admission Settings"
PROGRAMME = "CLAT Programme"
ROUND = "CLAT Admission Round"
CANDIDATE = "CLAT Admission Candidate"
FEE = "CLAT Round Fee"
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
LEVELS = {
	"UG": {
		"name": "BA LLB",
		"programme_name": "B.A., LL.B. (Hons.)",
		"fees": "fee_structure_ug",
		"singles": {
			"tpl_form": "tpl_form_ug",
			"tpl_acceptance": "tpl_acceptance_ug",
			"tpl_fee": "tpl_fee_ug",
			"fee_details_url": "fee_details_url_ug",
		},
	},
	"PG": {
		"name": "LLM",
		"programme_name": "LL.M.",
		"fees": "fee_structure_pg",
		"singles": {
			"tpl_form": "tpl_form_pg",
			"tpl_acceptance": "tpl_acceptance_pg",
			"tpl_fee": "tpl_fee_pg",
			"fee_details_url": "fee_details_url_pg",
			"financial_aid_form_url": "financial_aid_form_url_pg",
		},
	},
}
OLD_SINGLES = [f for spec in LEVELS.values() for f in spec["singles"].values()]
OLD_TABLES = {
	FEE: ("fee_structure_ug", "fee_structure_pg"),
	"CLAT Verifier": (
		"verifiers_ug",
		"verifiers_pg",
		"document_verifiers_ug",
		"document_verifiers_pg",
		"correction_reviewers_ug",
		"correction_reviewers_pg",
	),
}


def execute():
	frappe.reload_doc("admission", "doctype", "clat_round_fee")
	frappe.reload_doc("admission", "doctype", "clat_programme")
	frappe.reload_doc("admission", "doctype", "clat_admission_round")
	frappe.reload_doc("admission", "doctype", "clat_admission_candidate")
	frappe.reload_doc("admission", "doctype", "clat_admission_settings")

	# the old fields are gone from the DocType: read their saved values straight from the table
	singles = dict(
		frappe.db.sql(
			"select field, value from `tabSingles` where doctype=%s and field in %s",
			(SETTINGS, tuple(OLD_SINGLES)),
		)
	)
	has_rounds = frappe.db.count(ROUND) > 0
	for level, spec in LEVELS.items():
		_programme(level, spec, singles, create=has_rounds or _has_settings_data(spec, singles))

	_link_rounds_and_candidates()

	frappe.db.sql("delete from `tabSingles` where doctype=%s and field in %s", (SETTINGS, tuple(OLD_SINGLES)))
	for child, fields in OLD_TABLES.items():
		frappe.db.delete(child, {"parenttype": SETTINGS, "parentfield": ["in", fields]})
	frappe.clear_cache(doctype=SETTINGS)


def _has_settings_data(spec, singles) -> bool:
	return any(singles.get(f) for f in spec["singles"].values()) or bool(
		frappe.db.exists(FEE, {"parenttype": SETTINGS, "parentfield": spec["fees"]})
	)


def _programme(level: str, spec: dict, singles: dict, create: bool):
	name = spec["name"]
	if not frappe.db.exists(PROGRAMME, name):
		# another programme of this level (e.g. the office already made it) takes the values
		name = frappe.db.get_value(PROGRAMME, {"programme_level": level}, "name", order_by="creation asc")
	if not name:
		if not create:
			return
		doc = frappe.new_doc(PROGRAMME)
		doc.update(
			{
				"short_name": spec["name"],
				"programme_name": spec["programme_name"],
				"programme_level": level,
				"enabled": 1,
				"programme": frappe.db.get_value(
					ROUND,
					{"programme_level": level, "programme": ["is", "set"]},
					"programme",
					order_by="creation desc",
				),
			}
		)
	else:
		doc = frappe.get_doc(PROGRAMME, name)

	for field, old in spec["singles"].items():
		if not doc.get(field) and singles.get(old):
			doc.set(field, singles[old])
	if not doc.fee_structure:
		for row in frappe.get_all(
			FEE,
			filters={"parenttype": SETTINGS, "parentfield": spec["fees"]},
			fields=list(FEE_FIELDS),
			order_by="idx asc",
		):
			doc.append("fee_structure", row)
	# system migration of the office's saved values: a template or programme removed since must not
	# stop the move (the office can pick another one on the programme)
	doc.flags.ignore_links = True
	doc.flags.ignore_permissions = True
	doc.save()


def _link_rounds_and_candidates():
	for r in frappe.get_all(
		ROUND, filters={"clat_programme": ["is", "not set"]}, fields=["name", "programme_level"]
	):
		level = "PG" if r.programme_level == "PG" else "UG"
		programme = frappe.db.get_value(
			PROGRAMME, {"programme_level": level}, "name", order_by="enabled desc, creation asc"
		)
		if programme:
			frappe.db.set_value(ROUND, r.name, "clat_programme", programme, update_modified=False)
	frappe.db.sql(
		"""update `tabCLAT Admission Candidate` c join `tabCLAT Admission Round` r on r.name = c.admission_round
		set c.clat_programme = r.clat_programme
		where r.clat_programme is not null and (c.clat_programme is null or c.clat_programme != r.clat_programme)"""
	)
