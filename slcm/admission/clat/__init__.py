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
# Not the date of birth (2026-12-14): the candidate confirms it in the form, as on the CLAT admit card
# (it no longer proves who they are at first login); a Consortium value only fills it in.
CONSORTIUM_FORM_FIELDS = ("gender", "mobile", "alternate_mobile")

# LLM (PG) candidates rank four concentrations on the portal form; the options are on the DocType.
CONCENTRATION_FIELDS = tuple(f"concentration_preference_{i}" for i in range(1, 5))

CLOSED_STATUSES = ("Withdrawn", "Cancelled", "Rejected")

FINAL_STATUSES = (*CLOSED_STATUSES, "Enrolled")


def filter_values(value) -> list:
	"""A report filter as a list: the office app sends several ticked values, Desk sends one."""
	if isinstance(value, list | tuple):
		return [v for v in value if v]
	return [value] if value else []


def consortium_locked_fields(candidate) -> list[str]:
	"""The form fields the candidate may not edit: given by the Consortium and still filled."""
	given = set((candidate.get("consortium_fields") or "").split())
	return [f for f in CONSORTIUM_FORM_FIELDS if f in given and candidate.get(f)]


def mark_consortium_fields(candidate, fields) -> None:
	"""Add `fields` (those with a value) to the candidate's Consortium-given fields."""
	given = set((candidate.get("consortium_fields") or "").split())
	given.update(f for f in fields if f in CONSORTIUM_FORM_FIELDS and candidate.get(f))
	candidate.consortium_fields = "\n".join(f for f in CONSORTIUM_FORM_FIELDS if f in given)


# Each mail: the field holding its Email Template and the candidate field stamped when it goes out.
# "per_programme": the field is on the candidate's CLAT Programme, not on CLAT Admission Settings.
MAIL_TYPES = {
	"form": {
		"label": "Admission Form",
		"template": "tpl_form",
		"per_programme": True,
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
		"template": "tpl_acceptance",
		"per_programme": True,
		"stamp": "acceptance_mail_sent_on",
	},
	"fee": {
		"label": "University Fee Payment",
		"template": "tpl_fee",
		"per_programme": True,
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
	# a bank transfer approved that does not complete the fee: its Electronic Fee Receipt goes with it
	"offline_payment_accepted": {
		"label": "Part Payment Received",
		"template": "tpl_offline_payment_accepted",
		"stamp": "offline_payment_accepted_mail_sent_on",
	},
	"offline_payment_rejected": {
		"label": "Offline Payment Not Accepted",
		"template": "tpl_offline_payment_rejected",
		"stamp": "offline_payment_rejected_mail_sent_on",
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
# a fee row for any own category on its allotted seat (Finance's sheet: General/OBC/BC/EWS/PwD/SC/ST)
FEE_GROUP_ALL = "General/OBC/BC/EWS/PwD/SC/ST"
PROGRAMME = "CLAT Programme"


def get_settings():
	return frappe.get_cached_doc(SETTINGS)


def default_programme(programme_level: str | None) -> str | None:
	"""The first CLAT Programme of a level (enabled ones first): for a round saved with only a level,
	as older callers do."""
	rows = frappe.get_all(
		PROGRAMME,
		filters={"programme_level": "PG" if programme_level == "PG" else "UG"},
		fields=["name"],
		order_by="enabled desc, creation asc",
		limit=1,
	)
	return rows[0].name if rows else None


def get_programme(name: str | None):
	"""The CLAT Programme record (cached), or None."""
	if not name or not frappe.db.exists(PROGRAMME, name):
		return None
	return frappe.get_cached_doc(PROGRAMME, name)


def programme_of(doc):
	"""The CLAT Programme of a candidate (its round's: the round decides, even before the candidate
	is saved again after a change) or of a round; else the default programme of its level."""
	name = None
	if doc.get("admission_round"):
		name = frappe.db.get_value(ROUND, doc.admission_round, "clat_programme")
	name = name or doc.get("clat_programme")
	return get_programme(name or default_programme(doc.get("programme_level")))


def programme_label(doc) -> str:
	"""Short name of the candidate's / round's programme (BA LLB, LLM, ...)."""
	p = programme_of(doc)
	return p.name if p else ""


def fee_structure(programme: str | None) -> list:
	"""Fee rows (one per category group) of a CLAT Programme."""
	p = get_programme(programme)
	return (p.fee_structure or []) if p else []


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


# Verifier teams per kind: kept on the CLAT Programme (Programmes → Verifier teams); a round may set
# its own list of a kind for that allotment list only (Round → Verifiers tab). Same field names on both.
TEAM_FIELDS = {
	"interview": "interview_verifier_team",
	"document": "document_verifier_team",
	"review": "correction_reviewer_team",
}
TEAM_LABELS = {
	"interview": "Interview Verifiers",
	"document": "Document Verifiers",
	"review": "Correction Reviewers",
}


def team_list(parenttype: str, parent: str | None, kind: str) -> list[str]:
	"""One record's own list of that kind (a round's or a programme's), in order."""
	if not parent:
		return []
	# internal lookup of the list itself; callers check access to the round / programme / candidate
	rows = frappe.get_all(
		"CLAT Verifier",
		filters={"parenttype": parenttype, "parent": parent, "parentfield": TEAM_FIELDS[kind]},
		fields=["user"],
		order_by="idx asc",
	)
	return list(dict.fromkeys(r.user for r in rows if r.user))


def resolve_team(round_name: str | None, kind: str = "interview") -> tuple[list[str], str]:
	"""The team in force for a round and where it comes from: the round's own list when it has one
	("round"), else its programme's ("programme"), else none ("": any user may be picked)."""
	if not round_name:
		return [], ""
	team = team_list(ROUND, round_name, kind)
	if team:
		return team, "round"
	programme = frappe.db.get_value(ROUND, round_name, "clat_programme")
	team = team_list(PROGRAMME, programme, kind)
	return (team, "programme") if team else ([], "")


def verifier_team(round_name: str | None, kind: str = "interview") -> list[str]:
	"""The team in force for a round (its own list, else its programme's); empty = any user."""
	return resolve_team(round_name, kind)[0]


def verifier_options(round_name: str | None, kind: str = "interview") -> list[dict]:
	"""The team as dropdown options: "Full Name (email)", enabled users only."""
	team = verifier_team(round_name, kind)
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


def check_verifier(round_name: str | None, verifier, kind: str = "interview"):
	"""Every verifier must be in the team in force for the round (no team set = any user)."""
	team = verifier_team(round_name, kind)
	for v in parse_verifiers(verifier):
		if not frappe.db.exists("User", v):
			frappe.throw(_("User {0} not found.").format(v))
		if team and v not in team:
			frappe.throw(
				_(
					"{0} is not in the {1} for this round. Add them on the programme (Programmes → Verifier teams), or on the round's Verifiers tab for this round only."
				).format(v, _(TEAM_LABELS[kind]))
			)


@frappe.whitelist(methods=["GET"])
def get_verifier_teams(round_name: str | None = None):
	"""Verifier dropdowns: one round's teams, or (no round) every round the user can read."""
	frappe.has_permission("CLAT Admission Candidate", "read", throw=True)
	if round_name:
		frappe.get_doc("CLAT Admission Round", round_name).check_permission("read")
		rounds = [round_name]
	else:
		rounds = frappe.get_list("CLAT Admission Round", pluck="name", limit_page_length=0)
	out = {}
	for kind in TEAM_FIELDS:
		seen, opts = set(), []
		for r in rounds:
			for o in verifier_options(r, kind):
				if o["value"] not in seen:
					seen.add(o["value"])
					opts.append(o)
		out[kind] = opts
	return out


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


def own_fee_group(doc) -> str:
	"""Category Group of the candidate's own category (the fee sheet's "Category" column)."""
	cat = doc.get("category") or ""
	if cat in ("SC", "ST"):
		return FEE_GROUP_SC_ST
	if cat in ("OBC", "EWS") or doc.get("is_pwd"):
		return FEE_GROUP_RESERVED
	return FEE_GROUP_GENERAL


def fee_seat(doc) -> str:
	"""The fee sheet's "Allotted Category" of the candidate's seat: General, KA-Students, OBC/EWS or
	SC/ST. Without an allotted category, the seat's vertical reservation (see seat_reservation)."""
	if doc.get("allotted_category") == "KA-Students":
		return "KA-Students"
	vertical = seat_reservation(doc)["vertical"]
	return {"OBC": "OBC/EWS", "EWS": "OBC/EWS", "SC": "SC/ST", "ST": "SC/ST"}.get(vertical, "General")


def match_fee_row(rows: list, doc):
	"""The programme's fee row for a candidate: their own category on their allotted seat, else the
	any-category row of that seat. Older rows without an Allotted Category match as before, by the
	Category Group from the own and allotted category (fee_category_group)."""
	seat, own = fee_seat(doc), own_fee_group(doc)
	by_seat = [r for r in rows if r.get("allotted_category") == seat]
	legacy = [r for r in rows if not r.get("allotted_category")]
	group = fee_category_group(doc)
	for candidates, wanted in (
		(by_seat, own),
		(by_seat, FEE_GROUP_ALL),
		(legacy, group),
		(legacy, FEE_GROUP_ALL),
	):
		row = next((r for r in candidates if r.get("fee_category") == wanted), None)
		if row:
			return row
	return None


def portal_url(token: str | None = None) -> str:
	"""The candidate portal's login page. `token` is ignored: since candidates log in with their
	admit card and password, the mailed link no longer carries anything secret."""
	base = (get_settings().portal_base_url or "").strip().rstrip("/")
	path = "/clat-admission"
	return f"{base}{path}" if base else get_url(path)
