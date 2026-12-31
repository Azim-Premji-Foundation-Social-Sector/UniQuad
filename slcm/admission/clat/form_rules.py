# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Field formats of the CLAT candidate form (portal). The page checks the same rules as the
candidate types (index.html, FIELD_RULES); this is the authority.

clean_and_validate(values, candidate) normalises what it can (mobile "+91 98450 12345" ->
"9845012345", PAN in capitals, spaces out of Aadhaar) and refuses the rest with one message
listing every field to correct. Empty optional fields are fine; required fields are checked
on submit (portal._validate_submission).
"""

import functools
import json
import os
import re

import frappe
from frappe import _
from frappe.utils import flt, getdate, today

MOBILE = re.compile(r"^[6-9]\d{9}$")
PINCODE = re.compile(r"^[1-9]\d{5}$")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
NAME = re.compile(r"^[A-Za-z][A-Za-z .'-]{0,99}$")
DISTRICT = re.compile(r"^[A-Za-z][A-Za-z .'()-]{0,99}$")
OUTSIDE_INDIA = "Outside India"


@functools.cache
def india_districts() -> dict:
	"""States and union territories of India with their districts (portal dropdowns, state check)."""
	with open(os.path.join(os.path.dirname(__file__), "india_districts.json")) as fh:
		return json.load(fh)


ID_FORMATS = {
	"Aadhaar Card": (re.compile(r"^[2-9]\d{11}$"), "12 digits, not starting with 0 or 1"),
	"PAN Card (with photo)": (re.compile(r"^[A-Z]{5}\d{4}[A-Z]$"), "like ABCDE1234F"),
	"Passport": (re.compile(r"^[A-Z]\d{7}$"), "one letter and 7 digits, like A1234567"),
	"Voter ID": (re.compile(r"^[A-Z]{3}\d{7}$"), "3 letters and 7 digits, like ABC1234567"),
	"Driving Licence": (re.compile(r"^[A-Z0-9]{10,16}$"), "10 to 16 letters and digits"),
	"Ration Card": (re.compile(r"^[A-Z0-9]{6,20}$"), "6 to 20 letters and digits"),
}
MOBILE_FIELDS = ("mobile", "alternate_mobile", "father_mobile", "mother_mobile", "guardian_mobile")
EMAIL_FIELDS = ("father_email", "mother_email", "guardian_email")
NAME_FIELDS = (
	"father_name",
	"mother_name",
	"guardian_name",
	"city",
	"nationality",
	"religion",
	"class_xii_city",
	"llb_city",
)
YEAR_FIELDS = ("class_x_year", "class_xii_year", "llb_year")
PERCENT_FIELDS = ("class_x_percentage", "class_xii_percentage")


def clean_mobile(v: str) -> str:
	d = re.sub(r"\D", "", v)
	if len(d) == 12 and d.startswith("91"):
		d = d[2:]
	elif len(d) == 11 and d.startswith("0"):
		d = d[1:]
	return d


def clean_and_validate(values: dict, candidate) -> dict:
	"""values: the form fields the candidate sent (strings). Returns the cleaned values."""
	errors = []

	def label(f):
		return _(candidate.meta.get_label(f))

	def bad(f, msg):
		errors.append(f"{label(f)}: {msg}")

	def text(f):
		v = values.get(f)
		return v.strip() if isinstance(v, str) else v

	for f in MOBILE_FIELDS:
		if text(f):
			values[f] = clean_mobile(text(f))
			if not MOBILE.match(values[f]):
				bad(f, _("enter a 10-digit mobile number starting with 6, 7, 8 or 9"))
	# compare with the mobile being sent, else the one already saved
	main_mobile = values.get("mobile") if "mobile" in values else clean_mobile(candidate.mobile or "")
	if main_mobile and values.get("alternate_mobile") == main_mobile:
		bad("alternate_mobile", _("must be different from the mobile number"))

	if text("pincode"):
		values["pincode"] = re.sub(r"\s", "", text("pincode"))
		if not PINCODE.match(values["pincode"]):
			bad("pincode", _("enter the 6-digit PIN code"))

	for f in EMAIL_FIELDS:
		if text(f):
			values[f] = text(f).lower()
			if not EMAIL.match(values[f]) or len(values[f]) > 140:
				bad(f, _("enter a valid email address"))

	# State from the list of states and union territories (india_districts.json), or Outside India;
	# District from that state's list, or typed when it is not listed (new districts)
	if text("state"):
		values["state"] = re.sub(r"\s+", " ", text("state"))
		if values["state"] not in (*india_districts(), OUTSIDE_INDIA):
			bad("state", _("choose the state from the list"))
	if text("district"):
		values["district"] = re.sub(r"\s+", " ", text("district"))
		if not DISTRICT.match(values["district"]):
			bad("district", _("use letters only (spaces, . ' - and brackets are allowed)"))

	for f in NAME_FIELDS:
		if text(f):
			values[f] = re.sub(r"\s+", " ", text(f))
			if not NAME.match(values[f]):
				bad(f, _("use letters only (spaces, . ' and - are allowed)"))

	if text("id_proof_number"):
		id_type = values.get("id_proof_type", candidate.id_proof_type)
		raw = text("id_proof_number").upper()
		values["id_proof_number"] = re.sub(r"[\s-]", "", raw)
		rule = ID_FORMATS.get(id_type)
		if rule and not rule[0].match(values["id_proof_number"]):
			bad("id_proof_number", _("for {0}: {1}").format(_(id_type), _(rule[1])))

	if text("date_of_birth"):
		try:
			dob = getdate(text("date_of_birth"))
		except Exception:
			dob = None
		if not dob or dob.year < 1950 or dob >= getdate(today()):
			bad("date_of_birth", _("enter a valid date of birth"))

	this_year = getdate(today()).year
	years = {}
	llb_awaiting = (values.get("llb_status") or candidate.llb_status) == "Awaiting Result (Undertaking)"
	for f in YEAR_FIELDS:
		v = text(f)
		if v not in (None, ""):
			# Class XII may be next year's: candidates still in Class XII apply ("Appearing"); likewise
			# the LL.B. of an LL.M. candidate whose result is awaited (Annexure-I declaration)
			next_year_ok = f == "class_xii_year" or (f == "llb_year" and llb_awaiting)
			last = this_year + 1 if next_year_ok else this_year
			if not re.match(r"^\d{4}$", str(v)) or not 1950 <= int(v) <= last:
				bad(f, _("enter a 4-digit year, not later than {0}").format(last))
			else:
				years[f] = int(v)
	# the year being sent, else the one already saved
	x_year = years.get("class_x_year") if "class_x_year" in values else candidate.class_x_year
	xii_year = years.get("class_xii_year") if "class_xii_year" in values else candidate.class_xii_year
	if years and x_year and xii_year and int(xii_year) <= int(x_year):
		bad("class_xii_year", _("must be after the Class X year"))

	for f in (*PERCENT_FIELDS, "llb_percentage"):
		v = text(f)
		if v not in (None, ""):
			try:
				n = float(v)
			except (TypeError, ValueError):
				n = -1
			if not 0 <= n <= 100:
				bad(
					f,
					_("enter a number from 0 to 100")
					if f != "llb_percentage"
					else _("enter the % (0-100) or CGPA (0-10)"),
				)
			else:
				values[f] = flt(n, 2)

	for f, limit in (
		("address", 300),
		("guardian_address", 300),
		("class_xii_school", 140),
		("llb_college", 140),
		("llb_university", 140),
	):
		if text(f) and len(text(f)) > limit:
			bad(f, _("keep it under {0} characters").format(limit))

	if errors:
		frappe.throw(
			_("Please correct these fields:")
			+ "<br>• "
			+ "<br>• ".join(frappe.utils.escape_html(e) for e in errors),
			title=_("Check the form"),
		)
	return values
