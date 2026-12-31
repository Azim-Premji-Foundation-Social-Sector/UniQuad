# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Confirmed CLAT candidate -> Student Master (same approach as PACE: slcm/pace/api/service/pace_to_student.py)."""

import frappe
from frappe import _
from frappe.utils import flt, nowdate

GENDER_MAP = {"Male": "Male", "Female": "Female", "Transgender": "Other"}
QUOTA_MAP = {"General": "General", "SC": "SC", "ST": "ST", "OBC": "OBC-NCL", "EWS": "EWS"}


def _doc_file(candidate, *keywords):
	"""File of the first uploaded document whose name contains every keyword (case-insensitive)."""
	for d in candidate.documents:
		name = (d.document_type or "").lower()
		if d.file and all(k in name for k in keywords):
			return d.file
	return None


def _split_name(full_name: str):
	parts = (full_name or "").split()
	if len(parts) <= 1:
		return full_name, None
	return " ".join(parts[:-1]), parts[-1]


def map_candidate_to_student(student, c):
	first, last = _split_name(c.candidate_name)
	student.first_name = first
	if student.meta.has_field("last_name"):
		student.last_name = last
	else:
		student.first_name = c.candidate_name
	student.application_number = c.name
	student.admission_type = "CLAT"
	student.admit_card_number = c.admit_card_number
	student.final_rank = str(c.clat_rank or "")
	student.final_vertical = c.allotted_category
	student.final_horizontal = c.horizontal_category
	student.allotment_round = c.admission_round
	student.programme_of_study = c.programme
	student.academic_year = c.academic_year
	student.level_of_study = "Postgraduate" if c.programme_level == "PG" else "Undergraduate"
	student.quota = QUOTA_MAP.get(c.category or c.allotted_category, "General")
	student.whether_ews = "Yes" if "EWS" in (c.category, c.allotted_category) else "No"
	student.pwd = c.is_pwd
	student.karnataka_category = "Yes" if c.is_karnataka_student else "No"
	student.ka_study_7yrs = 1 if c.is_karnataka_student else 0

	gender = GENDER_MAP.get(c.gender)
	if gender and frappe.db.exists("Genders", gender):
		student.gender = gender
	student.dob = c.date_of_birth
	student.email = c.email
	student.personal_email = c.email
	student.phone = c.mobile
	student.alternate_phone = c.alternate_mobile
	student.nationality = c.nationality
	student.religion = c.religion
	student.present_address = c.address
	student.permanent_address = c.address
	student.city = c.city
	student.district = c.district
	if c.state and frappe.db.exists("State", c.state):
		student.state = c.state
	student.pincode = c.pincode
	student.country = "India"
	student.are_you_a_resident_of_bengaluru = c.is_bengaluru_resident
	student.is_hosteller = 1 if (c.hostel_required == "Yes" and c.accommodation_eligible) else 0

	student.class_x_board = c.class_x_board
	student.class_x_completion_year = str(c.class_x_year or "")
	student.class_x_percentage = c.class_x_percentage
	student.class_xii_school = c.class_xii_school
	student.class_xii_board = c.class_xii_board
	student.class_xii_completion_year = str(c.class_xii_year or "")
	student.class_xii_percentage = c.class_xii_percentage

	student.passport_size_photo = _doc_file(c, "photo")
	student.std_x_marksheet = _doc_file(c, "class x ") or _doc_file(c, "class x")
	student.class_xii_marksheet = c.class_xii_final_marksheet or _doc_file(c, "class xii", "marksheet")
	student.caste_certificate = _doc_file(c, "caste")
	student.ews_certificate = _doc_file(c, "ews")
	student.pwd_certificate = _doc_file(c, "disab")
	student.ka_study_7yrs_certificate = _doc_file(c, "karnataka")
	student.id_proof_govt_issued_photo_id = _doc_file(c, "photo id")
	student.entrance_exam_score_marksheet = _doc_file(c, "admit card")

	for relation, name, phone, email, occupation in (
		("Father", c.father_name, c.father_mobile, c.father_email, c.father_occupation),
		("Mother", c.mother_name, c.mother_mobile, c.mother_email, c.mother_occupation),
		("Guardian", c.guardian_name, c.guardian_mobile, c.guardian_email, None),
	):
		if name:
			student.append(
				"parents",
				{
					"relation": relation,
					"first_name": name,
					"phone": phone,
					"email": email,
					"occupation": occupation,
				},
			)

	if c.financial_aid_status == "Approved":
		student.whether_student_is_scholarship_beneficiary = "Yes"
		student.if_yes = "University Financial Aid"
	if c.applied_pm_vidyalaxmi == "Yes":
		student.availed_education_loan = "Yes"
		student.education_loan_scheme = "PM Vidyalaxmi"

	student.student_status = "Active"
	student.account_status = "Active"
	student.date_of_registration = nowdate()
	return student


def create_student_from_candidate(candidate) -> str:
	"""Create (or find) the Student Master for a confirmed candidate; returns its name."""
	existing = frappe.db.get_value("Student Master", {"application_number": candidate.name}, "name")
	if existing:
		record_financial_aid(candidate, existing)
		return existing
	dup = frappe.db.get_value(
		"Student Master", {"email": candidate.email, "student_status": "Active"}, "name"
	)
	if dup:
		frappe.throw(_("An active Student Master ({0}) already uses {1}.").format(dup, candidate.email))

	student = frappe.new_doc("Student Master")
	map_candidate_to_student(student, candidate)
	# Registration fields (section, batch, ...) are completed later in the Student Registration workflow,
	# so mandatory checks are relaxed here; the admission office has already confirmed the candidate.
	student.flags.ignore_permissions = True
	student.flags.ignore_mandatory = True
	student.insert()
	record_financial_aid(candidate, student.name)
	return student.name


def record_financial_aid(candidate, student: str) -> str | None:
	"""Approved CLAT financial aid → SLCM's University Financial Aid for the admission year, the waiver
	split as in SLCM (Tuition & Facilities, Hostel & Mess), so SLCM fees and reports see it. Once per
	student and year (the DocType refuses a second); nothing without an academic year or a waiver."""
	aid_tuition = flt(candidate.aid_tuition_fee)
	aid_housing = flt(candidate.aid_housing_fee)
	if (
		candidate.financial_aid_status != "Approved"
		or not candidate.academic_year
		or not (aid_tuition or aid_housing)
	):
		return None
	doctype = "University Financial Aid"
	existing = frappe.db.get_value(
		doctype, {"student": student, "academic_year": candidate.academic_year}, "name"
	)
	if existing:
		return existing
	ufa = frappe.new_doc(doctype)
	ufa.update(
		{
			"student": student,
			"academic_year": candidate.academic_year,
			"email_id": candidate.email,
			"year_of_study": "1st-year",
			"tuition_facilities": aid_tuition,
			"hostel_mess": aid_housing,
			"status_of_acceptance": "Accepted",
			"remarks": _("CLAT admission {0}: approved University Financial Aid (fee waiver).").format(
				candidate.name
			),
		}
	)
	# system step of the admission (the office already approved the aid on the candidate)
	ufa.flags.ignore_permissions = True
	ufa.insert()
	return ufa.name
