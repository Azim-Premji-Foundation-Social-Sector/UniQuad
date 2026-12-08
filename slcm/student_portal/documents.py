"""Documents page (old www/student-portal/documents.py): digital ID card, transcripts and the
files uploaded to the student's record. Downloads stay on the existing, student-checked endpoints
(slcm.api.student_portal.download_student_record_pdf / download_student_master_document).

The old page's Certificates section was commented out in its template; its rows still counted in
"Documents Ready", which is kept the same.
"""

import frappe
from frappe.utils import formatdate

from slcm.student_portal.access import viewable_file_url

# Student Master attachments a student may download (same list as the old page; each is also in
# slcm.api.student_portal._STUDENT_MASTER_DOWNLOADABLE_FIELDS)
STUDENT_DOC_FIELDS = (
	("aadhaar_card", "Aadhaar Card"),
	("pan_card", "PAN Card"),
	("passport", "Passport"),
	("pwd_certificate", "PWD Certificate"),
	("std_x_marksheet", "Class X Marksheet"),
	("class_xii_marksheet", "Class XII Marksheet"),
	("ug_certificate", "UG Degree Certificate"),
	("ug_transcripts", "UG Transcripts / Marksheets"),
	("transfer_certificate", "Transfer Certificate"),
	("entrance_exam_score_marksheet", "Entrance Exam Scoresheet"),
	("offer_letter", "Offer Letter"),
	("phd_proposal", "PhD Proposal"),
	("posh_anti_ragging_declaration", "PoSH & Anti-Ragging Declaration"),
	("student_declaration", "Student Declaration"),
	("parent_declaration", "Parent Declaration"),
)


def _fields(doctype, wanted):
	meta = frappe.get_meta(doctype)
	valid = {"name", "creation", "modified", "owner", "docstatus"} | {
		df.fieldname for df in meta.fields if df.fieldname
	}
	return [f for f in wanted if f in valid]


def _date(value):
	return formatdate(value, "dd MMM yyyy") if value else ""


def build(student: str, show_uploaded: bool) -> dict:
	transcripts = frappe.get_all(
		"Student Transcript",
		filters={"student": student},
		fields=_fields("Student Transcript", ["name", "transcript_type", "status", "generation_date"]),
		order_by="creation desc",
		ignore_permissions=True,
	)
	# Interim first, then Final (as the old page listed them)
	ordered = [t for t in transcripts if t.transcript_type == "Interim"] + [
		t for t in transcripts if t.transcript_type == "Final"
	]

	cards = frappe.get_all(
		"ID Card Generation",
		filters={"student": student, "card_type": "Student"},
		fields=_fields(
			"ID Card Generation",
			[
				"name",
				"card_status",
				"issue_date",
				"expiry_date",
				"front_id_image",
				"back_id_image",
				"cancellation_reason",
			],
		),
		order_by="modified desc",
		ignore_permissions=True,
	)
	active = cards[0] if cards else None

	cert_count = (
		frappe.db.count("Student Certificate", {"student": student})
		if frappe.db.exists("DocType", "Student Certificate")
		else 0
	)
	has_enrollment = bool(frappe.db.exists("Student Enrollment", {"student": student}))

	uploaded = []
	if show_uploaded:
		meta_fields = {df.fieldname for df in frappe.get_meta("Student Master").fields}
		names = [f for f, _ in STUDENT_DOC_FIELDS if f in meta_fields]
		values = frappe.db.get_value("Student Master", student, names, as_dict=True) if names else {}
		uploaded = [
			{"fieldname": f, "label": label} for f, label in STUDENT_DOC_FIELDS if (values or {}).get(f)
		]

	s = frappe.db.get_value("Student Master", student, ["passport_size_photo"], as_dict=True) or {}

	return {
		"id_card": {
			"name": active.name,
			"status": active.card_status or "Draft",
			"issue_date": _date(active.get("issue_date")),
			"expiry_date": _date(active.get("expiry_date")),
			"front_image": viewable_file_url(active.get("front_id_image")),
			"back_image": viewable_file_url(active.get("back_id_image")),
			"cancellation_reason": active.get("cancellation_reason") or "",
		}
		if active
		else None,
		"photo": viewable_file_url(s.get("passport_size_photo")),
		"transcripts": [
			{
				"name": t.name,
				# "Final" is issued as the Provisional Transcript
				"title": "Provisional Transcript"
				if t.transcript_type == "Final"
				else f"{t.transcript_type or ''} Transcript".strip(),
				"status": t.get("status") or "Generated",
				"generated_on": _date(t.get("generation_date")),
			}
			for t in ordered
		],
		"uploaded": uploaded,
		"show_uploaded": bool(show_uploaded),
		"counts": {
			"total": len(transcripts)
			+ cert_count
			+ len(cards)
			+ len(uploaded)
			+ (1 if has_enrollment else 0),
			"transcripts": len(ordered),
			"id_cards": len(cards),
		},
	}
