# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT counselling admission: the University's side of the CLAT Consortium allotment.

Flow (see spec/admission/clat-admission.md):
  Allotted -> Form Sent -> Form Submitted -> Interview Scheduled
    -> Provisionally Verified | Returned for Correction | Rejected
    -> Provisionally Accepted (office checked the Consortium confirmation fee)
    -> Fee Pending -> Fee Paid -> Admission Confirmed -> Enrolled
  Withdrawn / Cancelled / Rejected close a candidate.
"""

import re

import frappe
from frappe import _
from frappe.utils import get_url

CANDIDATE = "CLAT Admission Candidate"
# the Class XII final marksheet (Appearing candidates) in Earlier Uploads
XII_FINAL_LABEL = "Class XII Marksheet (final result)"
ROUND = "CLAT Admission Round"
SETTINGS = "CLAT Admission Settings"

# Portal form fields the Consortium allotment list can fill. Once the Consortium (the import, or the
# office entering the list by hand) gives a value, the candidate sees it greyed out and cannot change
# it; the office corrects it on the desk form. The candidate field `consortium_fields` records which.
CONSORTIUM_FORM_FIELDS = ("gender", "date_of_birth", "mobile", "alternate_mobile")

CLOSED_STATUSES = ("Withdrawn", "Cancelled", "Rejected")

FINAL_STATUSES = (*CLOSED_STATUSES, "Enrolled")


def consortium_locked_fields(candidate) -> list[str]:
	"""The form fields the candidate may not edit: given by the Consortium and still filled."""
	given = set((candidate.get("consortium_fields") or "").split())
	return [f for f in CONSORTIUM_FORM_FIELDS if f in given and candidate.get(f)]


def mark_consortium_fields(candidate, fields) -> None:
	"""Add `fields` (those with a value) to the candidate's Consortium-given fields."""
	given = set((candidate.get("consortium_fields") or "").split())
	given.update(f for f in fields if f in CONSORTIUM_FORM_FIELDS and candidate.get(f))
	candidate.consortium_fields = "\n".join(f for f in CONSORTIUM_FORM_FIELDS if f in given)


# Each mail: the settings field(s) holding its Email Template (UG, PG) and the candidate
# field stamped when it goes out.
MAIL_TYPES = {
	"form": {
		"label": "Admission Form",
		"template": ("tpl_form_ug", "tpl_form_pg"),
		"stamp": "form_mail_sent_on",
	},
	"form_reminder": {
		"label": "Form Reminder",
		"template": "tpl_form_reminder",
		"stamp": "form_reminder_sent_on",
	},
	"interview": {
		"label": "Interview Schedule",
		"template": "tpl_interview",
		"stamp": "interview_mail_sent_on",
	},
	"deficiency": {
		"label": "Returned for Correction",
		"template": "tpl_deficiency",
		"stamp": "deficiency_mail_sent_on",
	},
	"acceptance": {
		"label": "Provisional Acceptance",
		"template": ("tpl_acceptance_ug", "tpl_acceptance_pg"),
		"stamp": "acceptance_mail_sent_on",
	},
	"fee": {
		"label": "University Fee Payment",
		"template": ("tpl_fee_ug", "tpl_fee_pg"),
		"stamp": "fee_mail_sent_on",
	},
	"fee_reminder": {
		"label": "Fee Reminder",
		"template": "tpl_fee_reminder",
		"stamp": "fee_reminder_sent_on",
	},
	"fee_received": {
		"label": "Fee Received",
		"template": "tpl_fee_received",
		"stamp": "fee_received_mail_sent_on",
	},
	"cancellation": {
		"label": "Admission Cancelled",
		"template": "tpl_cancellation",
		"stamp": "cancellation_mail_sent_on",
	},
	"form_received": {
		"label": "Application Form Received",
		"template": "tpl_form_received",
		"stamp": "form_received_mail_sent_on",
	},
	"corrections_received": {
		"label": "Corrected Documents Received",
		"template": "tpl_corrections_received",
		"stamp": "corrections_received_mail_sent_on",
	},
	"reporting": {"label": "Reporting Day", "template": "tpl_reporting", "stamp": "reporting_mail_sent_on"},
	"xii_reminder": {
		"label": "Class XII Reminder",
		"template": "tpl_xii_reminder",
		"stamp": "xii_reminder_sent_on",
	},
}

FEE_GROUP_SC_ST = "SC/ST"
FEE_GROUP_RESERVED = "OBC/BC/EWS/PwD"
FEE_GROUP_GENERAL = "General"


def get_settings():
	return frappe.get_cached_doc(SETTINGS)


VERTICALS = ("General", "EWS", "OBC", "SC", "ST")
# prefix of a Consortium horizontal code ("OBC-KA*", "GC-KA") -> vertical category of the seat
VERTICAL_PREFIX = {
	"GC": "General",
	"GEN": "General",
	"UR": "General",
	"OBC": "OBC",
	"EWS": "EWS",
	"SC": "SC",
	"ST": "ST",
}


def seat_reservation(doc) -> dict:
	"""The allotted seat as vertical + horizontal reservation, from the Consortium list.

	Vertical: the allotted category (General / EWS / OBC / SC / ST); "KA-Students" is a General seat
	under the Karnataka quota. When the allotted category is missing, the prefix of the horizontal
	code is used ("SC-KA*" -> SC), then the candidate's own category.
	Horizontal (any combination): Karnataka Student ("…-KA", "KA-Students" or ticked by staff),
	PwD ("PWD", or ticked by staff) and Women ("W"). The "*" in Consortium codes does not change
	the reservation and is ignored. Documents are required for the seat held, not the candidate's
	own category: an OBC candidate on a General seat needs no caste certificate, a General
	candidate on an EWS seat needs the EWS certificate.
	"""
	allotted = doc.get("allotted_category") or ""
	code = (doc.get("horizontal_category") or "").upper().replace("*", "")
	tokens = {t for t in re.split(r"[^A-Z]+", code) if t}
	vertical = allotted if allotted in VERTICALS else ""
	if not vertical and allotted != "KA-Students":
		vertical = next((VERTICAL_PREFIX[t] for t in tokens if t in VERTICAL_PREFIX), "")
	vertical = vertical or ("General" if allotted == "KA-Students" else (doc.get("category") or "General"))
	horizontal = []
	if "KA" in tokens or allotted == "KA-Students" or doc.get("is_karnataka_student"):
		horizontal.append("Karnataka Student")
	if "PWD" in tokens or doc.get("is_pwd"):
		horizontal.append("PwD")
	if tokens & {"W", "WOMEN"}:
		horizontal.append("Women")
	return {
		"vertical": vertical,
		"horizontal": horizontal,
		"label": seat_label(vertical, horizontal),
	}


def seat_label(vertical: str, horizontal: list[str]) -> str:
	"""The seat as the office writes it: PwD first, then the vertical, then Karnataka / Women,
	e.g. "PWD-General-Karnataka", "PWD-SC-Karnataka", "SC-Karnataka", "PWD-General-Women", "ST-Women"."""
	parts = ["PWD"] if "PwD" in horizontal else []
	parts.append(vertical)
	parts += [
		short
		for name, short in (("Karnataka Student", "Karnataka"), ("Women", "Women"))
		if name in horizontal
	]
	return "-".join(parts)


def verifier_team(programme_level: str | None) -> list[str]:
	"""Verifiers set in CLAT Admission Settings for BA LLB (UG) or LLM (PG); empty = no team set."""
	settings = get_settings()
	rows = settings.verifiers_pg if programme_level == "PG" else settings.verifiers_ug
	return list(dict.fromkeys(r.user for r in rows or [] if r.user))


def verifier_options(programme_level: str | None) -> list[dict]:
	"""The team as dropdown options: "Full Name (email)", enabled users only."""
	team = verifier_team(programme_level)
	if not team:
		return []
	names = {
		u.name: u.full_name
		for u in frappe.get_all(
			"User", filters={"name": ["in", team], "enabled": 1}, fields=["name", "full_name"]
		)
	}
	return [{"value": u, "label": f"{names[u]} ({u})" if names.get(u) else u} for u in team if u in names]


def parse_verifiers(value) -> list[str]:
	"""One verifier, a list, a JSON list or a comma-separated string -> unique user ids."""
	if not value:
		return []
	if isinstance(value, str):
		value = value.strip()
		value = frappe.parse_json(value) if value.startswith("[") else value.split(",")
	if not isinstance(value, list | tuple):
		frappe.throw(_("Invalid verifiers."))
	out = []
	for v in value:
		v = (v.get("user") if isinstance(v, dict) else str(v or "")).strip()
		if v and v not in out:
			out.append(v)
	return out


def check_verifier(programme_level: str | None, verifier):
	"""Every verifier must be in the programme's team (no team set = any user)."""
	team = verifier_team(programme_level)
	for v in parse_verifiers(verifier):
		if not frappe.db.exists("User", v):
			frappe.throw(_("User {0} not found.").format(v))
		if team and v not in team:
			frappe.throw(
				_(
					"{0} is not in the verifier team for {1}. Add them in CLAT Admission Settings → Verifier teams."
				).format(v, "LLM" if programme_level == "PG" else "BA LLB")
			)


@frappe.whitelist(methods=["GET"])
def get_verifier_teams():
	"""Verifier dropdowns of the candidate list and the round form."""
	frappe.has_permission("CLAT Admission Candidate", "read", throw=True)
	return {"UG": verifier_options("UG"), "PG": verifier_options("PG")}


def fee_category_group(doc) -> str:
	"""Fee column of the notification's fee table that applies to this candidate.

	Uses the candidate's own category and the allotted category: either one being SC/ST
	puts them in SC/ST; OBC, EWS or PwD puts them in the reserved column.
	"""
	cats = {doc.get("category") or "", doc.get("allotted_category") or ""}
	if cats & {"SC", "ST"}:
		return FEE_GROUP_SC_ST
	if cats & {"OBC", "EWS"} or doc.get("is_pwd"):
		return FEE_GROUP_RESERVED
	return FEE_GROUP_GENERAL


def portal_url(token: str | None = None) -> str:
	"""The candidate portal's login page. `token` is ignored: since candidates log in with their
	admit card and password, the mailed link no longer carries anything secret."""
	base = (get_settings().portal_base_url or "").strip().rstrip("/")
	path = "/clat-admission"
	return f"{base}{path}" if base else get_url(path)
