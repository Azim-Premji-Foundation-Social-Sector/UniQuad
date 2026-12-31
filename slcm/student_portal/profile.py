"""My Profile (old www/student-portal/profile.py): personal, contact, academic, bank, guardian,
hostel and prior-qualification details of the signed-in student, plus the guardian write.

Fixes against the old page:
  - guardians never showed: the query asked Student Parent for middle_name / last_name, which it
    doesn't have, so it failed and the list was always empty;
  - the Hostel card said "Resident · Hostel accommodation allotted" for every student and read a
    hostel_name field that doesn't exist: it now follows is_hosteller and shows the Hostel / bed;
  - Department / Batch / Current Term showed "AAD" / "N/A" / the site's term when empty: now "—";
  - add guardian: POST only, validated (relation from the field's options, e-mail and phone
    format, no duplicate e-mail, at most MAX_GUARDIANS), last name kept (Student Parent has one
    name field; the old call dropped it), the row is inserted without re-saving the whole Student
    Master (whose hooks re-ran fee and RFID logic), and a comment records who added it.
"""

import re

import frappe
from frappe import _
from frappe.utils import cstr, format_datetime, formatdate, now_datetime, validate_email_address

from slcm.student_portal.access import portal_user, viewable_file_url

MAX_GUARDIANS = 6
PHONE_RE = re.compile(r"^\+?[0-9][0-9 \-]{5,18}[0-9]$")


def _mask_account(acct):
	acct = str(acct or "")
	return ("•••• " + acct[-4:]) if len(acct) > 4 else acct


def _mask_ifsc(ifsc):
	ifsc = str(ifsc or "")
	return ("••••" + ifsc[-4:]) if len(ifsc) > 4 else ifsc


def relations() -> list[str]:
	"""Options of Student Parent.relation (Father / Mother / Guardian)."""
	opts = frappe.get_meta("Student Parent").get_field("relation").options or ""
	return [o for o in opts.split("\n") if o.strip()]


def guardians(student: str) -> list[dict]:
	rows = frappe.get_all(
		"Student Parent",
		filters={"parent": student, "parenttype": "Student Master", "parentfield": "parents"},
		fields=["name", "relation", "first_name", "phone", "email", "occupation"],
		order_by="idx asc",
		ignore_permissions=True,
	)
	return [
		{
			"name": p.name,
			"full_name": p.first_name or "—",
			"relation": p.relation or "",
			"phone": p.phone or "",
			"email": p.email or "",
			"occupation": p.occupation or "",
		}
		for p in rows
	]


def build(student: str) -> dict:
	from slcm.api.student_portal import BANK_DETAIL_FIELDS
	from slcm.slcm.doctype.student_enrollment.student_enrollment import get_current_log
	from slcm.slcm.utils.exam_schedule import get_student_programme

	s = frappe.get_doc("Student Master", student)
	full_name = s.first_name or s.name  # the "Full Name" field
	enrollment = frappe.db.get_value(
		"Student Enrollment", {"student": student, "status": "Enrolled"}, "name", order_by="creation desc"
	)
	log = get_current_log(enrollment) if enrollment else None

	try:
		programme = get_student_programme(student) or ""
	except Exception:
		programme = ""

	profile = {
		"full_name": full_name,
		"photo": viewable_file_url(s.passport_size_photo),
		"registration_id": s.registration_id or "",
		"student_id": s.registration_id or s.name,
		"student_status": s.student_status or "",
		# Personal
		"dob": formatdate(s.dob, "dd MMMM yyyy") if s.dob else "",
		"gender": s.gender or "",
		"nationality": s.nationality or "",
		"quota": s.quota or "",
		# Contact
		"login_email": "" if portal_user() == "Guest" else portal_user(),
		"official_email": s.official_email_id or "",
		"personal_email": s.personal_email or "",
		"phone": s.phone or "",
		"present_address": s.present_address or "",
		"permanent_address": s.permanent_address or "",
		# Academic
		"programme": programme,
		"department": s.get("department") or "",
		"batch": s.batch or "",
		"current_term": s.current_term or "",
		"current_year": (log.year_no if log else None) or s.current_year or "",
		"academic_year": s.academic_year or "",
		"admission_type": s.get("admission_type") or "",
		# Hostel
		"is_hosteller": bool(s.is_hosteller),
		"hostel": s.get("hostel") or "",
		# the room / bed numbers, as on the Hostel page (the links are record names like "<Hostel>-RM-001")
		"hostel_room": cstr(frappe.db.get_value("Hostel Room", s.hostel_room, "room_number") or s.hostel_room)
		if s.hostel_room
		else "",
		"hostel_bed": cstr(frappe.db.get_value("Hostel Bed", s.hostel_bed, "bed_no") or s.hostel_bed)
		if s.hostel_bed
		else "",
		"meal_plan": s.get("meal_plan") or "",
	}

	submitted = bool(s.bank_details_submitted)
	bank = {
		"submitted": submitted,
		"submitted_on": format_datetime(s.bank_details_submitted_on, "dd MMM yyyy, hh:mm a")
		if s.bank_details_submitted_on
		else "",
		"savings_account_number": _mask_account(s.savings_account_number),
		"savings_account_holder_name": s.savings_account_holder_name or "",
		"savings_bank_name": s.savings_bank_name or "",
		"savings_branch_name": s.savings_branch_name or "",
		"savings_ifsc_code": _mask_ifsc(s.savings_ifsc_code),
		"availed_education_loan": s.availed_education_loan or "",
		"education_loan_scheme": s.education_loan_scheme or "",
		"other_loan_scheme": s.other_loan_scheme or "",
		"loan_account_number": _mask_account(s.loan_account_number),
		"loan_account_holder_name": s.loan_account_holder_name or "",
		"loan_bank_name": s.loan_bank_name or "",
		"loan_branch_name": s.loan_branch_name or "",
		"loan_ifsc_code": _mask_ifsc(s.loan_ifsc_code),
		# On file? (the link only when this user may open the private file)
		"has_savings_passbook": bool(s.get("savings_passbook")),
		"savings_passbook_url": viewable_file_url(s.get("savings_passbook")),
		"has_loan_passbook": bool(s.get("loan_passbook")),
		"loan_passbook_url": viewable_file_url(s.get("loan_passbook")),
		# Unmasked values pre-fill the one-time form; only sent while it is still editable
		"prefill": {} if submitted else {f: cstr(s.get(f)) for f in BANK_DETAIL_FIELDS},
	}

	ug = frappe.get_all(
		"UG Degree Detail",
		filters={"parent": student, "parenttype": "Student Master"},
		fields=["ug_program", "college", "year_of_completion", "ug_cgpa"],
		order_by="idx asc",
		ignore_permissions=True,
	)

	return {
		"profile": profile,
		"bank": bank,
		"guardians": guardians(student),
		"relations": relations(),
		"ug_degrees": [
			{
				"degree": d.ug_program or "",
				"institution": d.college or "",
				"year_of_passing": cstr(d.year_of_completion),
				"percentage": cstr(d.ug_cgpa),
			}
			for d in ug
		],
	}


def add_guardian(
	student: str, first_name: str, last_name: str, relation: str, phone: str, email: str, occupation: str
) -> dict:
	first_name, last_name = cstr(first_name).strip(), cstr(last_name).strip()
	relation, phone = cstr(relation).strip(), cstr(phone).strip()
	email, occupation = cstr(email).strip().lower(), cstr(occupation).strip()

	if not first_name or not relation:
		frappe.throw(_("First Name and Relation are required."))
	if relation not in relations():
		frappe.throw(_("Relation must be one of: {0}.").format(", ".join(relations())))
	full_name = " ".join(x for x in (first_name, last_name) if x)
	if len(full_name) > 140 or len(occupation) > 140:
		frappe.throw(_("Name and occupation must be 140 characters or fewer."))
	if phone and not PHONE_RE.match(phone):
		frappe.throw(_("Please enter a valid phone number."))
	if email and not validate_email_address(email):
		frappe.throw(_("Please enter a valid email address."))

	existing = guardians(student)
	if len(existing) >= MAX_GUARDIANS:
		frappe.throw(
			_(
				"You can add at most {0} parents / guardians. Please contact the administration office."
			).format(MAX_GUARDIANS)
		)
	if email and any((g["email"] or "").lower() == email for g in existing):
		frappe.throw(_("A parent / guardian with this email is already on your record."))
	own = (
		frappe.db.get_value(
			"Student Master", student, ["user", "email", "official_email_id", "personal_email"], as_dict=True
		)
		or {}
	)
	if email and email in {cstr(v).lower() for v in own.values() if v}:
		frappe.throw(_("Please enter the parent's / guardian's own email, not yours."))

	row = frappe.get_doc(
		{
			"doctype": "Student Parent",
			"parent": student,
			"parenttype": "Student Master",
			"parentfield": "parents",
			"idx": len(existing) + 1,
			"first_name": full_name,
			"relation": relation,
			"phone": phone,
			"email": email,
			"occupation": occupation,
		}
	)
	# Only the child row is written, after the checks above: no full Student Master save (its
	# hooks re-run fee-structure and RFID logic), and no Student Parent controller (its validate
	# reads fields the DocType doesn't have and fails). Students have no write permission on
	# Student Master; this is their own record, resolved by require_student().
	now = now_datetime()
	row.update(
		{
			"name": frappe.generate_hash(length=10),
			"creation": now,
			"modified": now,
			"owner": frappe.session.user,
			"modified_by": frappe.session.user,
		}
	)
	row.db_insert()
	frappe.get_doc("Student Master", student).add_comment(
		"Info",
		_("Parent / guardian {0} ({1}{2}) added by the student from the Student Portal.").format(
			full_name, relation, f", {email}" if email else ""
		),
	)
	return {"guardians": guardians(student)}
