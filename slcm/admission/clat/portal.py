# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Candidate portal API (/clat-admission?token=...).

Candidates do not log in: the admission form mail carries a personal link with a random
256-bit token, like the Google Form the office used before. Every endpoint here is Guest,
resolves the candidate from that token only, is rate-limited per IP, and returns or changes
only that candidate's own form fields.
The guest endpoints below carry `# nosemgrep` (guest-whitelisted-method) after this review.
"""

import base64
import os
import re

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, get_datetime, now_datetime

from slcm.admission.clat import CANDIDATE, ROUND, get_settings

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{30,64}$")
XII_APPEARING = "Appearing (Declaration)"

# Fields the candidate may fill. Allotment data from the Consortium (name, admit card, rank,
# category, email) and every office field stay read-only.
FORM_FIELDS = (
	"gender",
	"date_of_birth",
	"mobile",
	"alternate_mobile",
	"nationality",
	"religion",
	"id_proof_type",
	"id_proof_number",
	"address",
	"city",
	"district",
	"state",
	"pincode",
	"is_bengaluru_resident",
	"hostel_required",
	"father_name",
	"father_mobile",
	"father_email",
	"father_occupation",
	"mother_name",
	"mother_mobile",
	"mother_email",
	"mother_occupation",
	"guardian_name",
	"guardian_mobile",
	"guardian_email",
	"guardian_address",
	"class_x_board",
	"class_x_year",
	"class_x_percentage",
	"class_xii_status",
	"class_xii_school",
	"class_xii_city",
	"class_xii_board",
	"class_xii_year",
	"class_xii_percentage",
	"llb_status",
	"llb_college",
	"llb_city",
	"llb_year",
	"llb_percentage",
	"previous_counselling_fee_details",
	"applied_pm_vidyalaxmi",
	"financial_aid_status",
	"decl_information_accurate",
	"decl_share_information",
	"decl_receive_communications",
	"decl_withdrawal_conditions",
)
REQUIRED_ON_SUBMIT = (
	"gender",
	"date_of_birth",
	"mobile",
	"nationality",
	"id_proof_type",
	"id_proof_number",
	"address",
	"city",
	"state",
	"pincode",
	"is_bengaluru_resident",
	"hostel_required",
	"class_x_board",
	"class_x_year",
	"class_xii_status",
)
REQUIRED_PG = ("llb_status", "llb_college", "llb_year")
DECLARATIONS = (
	"decl_information_accurate",
	"decl_share_information",
	"decl_receive_communications",
	"decl_withdrawal_conditions",
)
MAGIC = {
	"pdf": (b"%PDF",),
	"jpg": (b"\xff\xd8\xff",),
	"jpeg": (b"\xff\xd8\xff",),
	"png": (b"\x89PNG\r\n\x1a\n",),
}
XII_FINAL = "__class_xii_final__"


# ---------------------------------------------------------------------- helpers


def _candidate(token: str):
	if not isinstance(token, str) or not TOKEN_RE.match(token or ""):
		frappe.throw(
			_("This link is not valid. Please use the link from your email."), frappe.PermissionError
		)
	name = frappe.db.get_value(CANDIDATE, {"portal_token": token}, "name")
	if not name:
		frappe.throw(
			_("This link is not valid. Please use the link from your email."), frappe.PermissionError
		)
	return frappe.get_doc(CANDIDATE, name)


def _is_open(candidate, round_doc) -> bool:
	"""Can the candidate change the form / uploads now?"""
	if candidate.portal_open_for_corrections:
		return True
	before_deadline = not round_doc.form_deadline or now_datetime() <= get_datetime(round_doc.form_deadline)
	if candidate.status in ("Allotted", "Form Sent"):
		return before_deadline
	if candidate.status in ("Form Submitted", "Interview Scheduled"):
		return before_deadline and bool(get_settings().allow_edit_after_submit)
	return False


def _corrections_only(candidate) -> bool:
	"""Submitted, then sent back by the office: only the documents sent back may change."""
	return candidate.status == "Documents Deficient" and bool(candidate.form_submitted_on)


def _can_reupload(candidate, row) -> bool:
	if not _corrections_only(candidate):
		return True
	if any(d.correction_requested for d in candidate.documents):
		return bool(row.correction_requested)
	# no row marked (sent back before rows were marked): the Deficient ones; with free text only, any
	if any(d.verification_status == "Deficient" for d in candidate.documents):
		return row.verification_status == "Deficient"
	return True


def _require_open(candidate):
	if not _is_open(candidate, frappe.get_cached_doc(ROUND, candidate.admission_round)):
		frappe.throw(_("The form is closed. Please write to the Admissions Office if you need a change."))


def _file_name(url):
	return os.path.basename(url or "")


# ---------------------------------------------------------------------- read


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])  # nosemgrep
@rate_limit(limit=60, seconds=60)
def get_portal_data(token: str):
	c = _candidate(token)
	r = frappe.get_cached_doc(ROUND, c.admission_round)
	s = get_settings()
	from slcm.admission.clat.payment import payment_window

	can_pay, pay_reason = payment_window(c)
	data = {
		"candidate": {f: c.get(f) for f in FORM_FIELDS},
		"profile": {
			"candidate_name": c.candidate_name,
			"admit_card_number": c.admit_card_number,
			"application_number": c.application_number,
			"clat_rank": c.clat_rank,
			"email": c.email,
			"category": c.category,
			"allotted_category": c.allotted_category,
			"is_pwd": c.is_pwd,
			"is_karnataka_student": c.is_karnataka_student,
			"programme_level": c.programme_level,
			"programme_name": "LL.M." if c.programme_level == "PG" else "B.A., LL.B. (Hons.)",
			"status": c.status,
			"form_submitted_on": c.form_submitted_on,
		},
		"schooling": [
			{
				"institution_name": r_.institution_name,
				"city": r_.city,
				"year_of_joining": r_.year_of_joining,
				"year_of_leaving": r_.year_of_leaving,
			}
			for r_ in c.schooling
		],
		"documents": [
			{
				"document_type": d.document_type,
				"is_mandatory": d.is_mandatory,
				"guidance": d.guidance,
				"uploaded": bool(d.file),
				"file_name": _file_name(d.file),
				"verification_status": d.verification_status,
				# the office's note is shown to the candidate only for a document sent back as Deficient
				"remarks": d.remarks if d.verification_status == "Deficient" else None,
				# in correction mode only the documents sent back can be replaced
				"can_upload": _can_reupload(c, d),
				"sent_back": _corrections_only(c) and _can_reupload(c, d),
			}
			for d in c.documents
		],
		"corrections_only": _corrections_only(c),
		"round": {
			"title": r.round_title,
			"form_deadline": r.form_deadline,
			"fee_opens_on": r.fee_opens_on,
			"fee_deadline": r.fee_deadline,
			"fa_deadline": r.fa_deadline,
			"reporting_date": r.reporting_date,
			"reporting_venue": r.reporting_venue,
			"orientation_date": r.orientation_date,
			"class_xii_deadline": r.class_xii_deadline,
		},
		"editable": _is_open(c, r),
		"deficiency": c.deficiency_details if c.status == "Documents Deficient" else None,
		# corrections sent back in and waiting for the office's check (status back in the verification queue)
		"corrections_submitted": bool(
			c.status in ("Form Submitted", "Interview Scheduled")
			and c.deficiency_details
			and c.document_verification_status == "Pending"
		),
		"interview": {
			"date": c.interview_date,
			"time": c.interview_time,
			"meeting_link": c.meeting_link,
			"meeting_id": c.meeting_id,
			"passcode": c.meeting_passcode,
			"status": c.interview_status,
		}
		if c.interview_date and c.status in ("Interview Scheduled", "Documents Deficient")
		else None,
		"fee": {
			"status": c.university_fee_status,
			"total_fee": c.total_fee,
			"less_counselling_fee": c.less_counselling_fee,
			"less_confirmation_fee": c.less_confirmation_fee,
			"net_fee_payable": c.net_fee_payable,
			"paid_amount": c.fee_paid_amount,
			"paid_on": c.fee_paid_on,
			"reference": c.payment_reference,
			"can_pay": can_pay,
			"reason": pay_reason,
		}
		if c.status in ("Fee Pending", "Fee Paid", "Admission Confirmed", "Enrolled")
		else None,
		"xii_upload_open": c.class_xii_status == XII_APPEARING
		and c.class_xii_compliance == "Pending"
		and c.status in ("Fee Paid", "Admission Confirmed", "Enrolled"),
		"xii_uploaded": bool(c.class_xii_final_marksheet),
		"closed_reason": c.cancellation_reason
		if c.status in ("Withdrawn", "Cancelled", "Rejected")
		else None,
		"links": {
			"admissions_email": s.admissions_email,
			"faq_url": s.faq_url,
			"fee_details_url": s.fee_details_url_pg if c.programme_level == "PG" else s.fee_details_url_ug,
			"financial_aid_policy_url": s.financial_aid_policy_url,
			"financial_aid_form_url": s.financial_aid_form_url,
			"pm_vidyalaxmi_url": s.pm_vidyalaxmi_url,
		},
		"upload": {
			"max_mb": cint(s.max_upload_size_mb) or 5,
			"types": [
				t.strip().lower().lstrip(".") for t in (s.allowed_file_types or "pdf").split(",") if t.strip()
			],
		},
		"karnataka_min_years": cint(s.karnataka_min_years) or 7,
		"university_name": s.university_name,
	}
	return data


# ---------------------------------------------------------------------- write


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=30, seconds=60)
def save_form(token: str, data: dict | str, submit: int = 0):
	c = _candidate(token)
	_require_open(c)
	data = frappe.parse_json(data) if isinstance(data, str) else (data or {})
	if not isinstance(data, dict):
		frappe.throw(_("Invalid form data."))

	if _corrections_only(c):
		# correction mode: the form itself is locked; only re-uploads (upload_document) and submitting
		if cint(submit):
			c.submit_form()
		return get_portal_data(token)

	values = {f: data.get(f) for f in FORM_FIELDS if f in data}
	for f in DECLARATIONS:
		if f in values:
			values[f] = 1 if cint(values[f]) else 0
	for f in ("class_x_year", "class_xii_year", "llb_year"):
		if values.get(f) not in (None, ""):
			values[f] = cint(values[f])
	for f, v in list(values.items()):
		if isinstance(v, str):
			values[f] = v.strip()[:500]
	# the candidate can only say whether they applied; Approved / Rejected is the University's decision
	if "financial_aid_status" in values and (
		values["financial_aid_status"] not in ("", "Not Applied", "Applied")
		or c.financial_aid_status in ("Approved", "Rejected")
	):
		values.pop("financial_aid_status")
	c.update(values)

	if "schooling" in data and c.is_karnataka_student:
		rows = data.get("schooling") or []
		if not isinstance(rows, list) or len(rows) > 15:
			frappe.throw(_("Invalid schooling details."))
		c.set("schooling", [])
		for row in rows:
			if not isinstance(row, dict) or not (row.get("institution_name") or "").strip():
				continue
			c.append(
				"schooling",
				{
					"institution_name": str(row.get("institution_name")).strip()[:140],
					"city": str(row.get("city") or "").strip()[:140],
					"year_of_joining": cint(row.get("year_of_joining")),
					"year_of_leaving": cint(row.get("year_of_leaving")),
				},
			)

	if cint(submit):
		_validate_submission(c)
		c.submit_form()
	else:
		c.save_as_system()
	return get_portal_data(token)


def _validate_submission(c):
	missing = [c.meta.get_label(f) for f in REQUIRED_ON_SUBMIT if not c.get(f)]
	if c.programme_level == "PG":
		missing += [c.meta.get_label(f) for f in REQUIRED_PG if not c.get(f)]
	if c.class_xii_status == "Passed" and not c.class_xii_board:
		missing.append(c.meta.get_label("class_xii_board"))
	if not (c.father_name or c.mother_name or c.guardian_name):
		missing.append(_("Parent or guardian name"))
	if missing:
		frappe.throw(_("Please fill: {0}").format(", ".join(missing)))
	if not all(c.get(f) for f in DECLARATIONS):
		frappe.throw(_("Please accept all the declarations."))
	if c.is_karnataka_student:
		min_years = cint(get_settings().karnataka_min_years) or 7
		c.karnataka_years_total = sum(
			max(cint(r.year_of_leaving) - cint(r.year_of_joining), 0) for r in c.schooling
		)
		if c.karnataka_years_total < min_years:
			frappe.throw(
				_(
					"Karnataka Students category needs at least {0} years of schooling in Karnataka; you have entered {1}."
				).format(min_years, c.karnataka_years_total)
			)


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=40, seconds=60)
def upload_document(token: str, document_type: str, filename: str, filedata: str):
	c = _candidate(token)
	s = get_settings()

	if document_type == XII_FINAL:
		if not (c.class_xii_status == XII_APPEARING and c.class_xii_compliance == "Pending"):
			frappe.throw(_("Class XII marksheet upload is not open for you."))
		row = None
	else:
		_require_open(c)
		row = next((d for d in c.documents if d.document_type == document_type), None)
		if not row:
			frappe.throw(_("Unknown document."))
		if not _can_reupload(c, row):
			frappe.throw(_("Only the documents sent back for correction can be uploaded now."))

	ext = (os.path.splitext(filename or "")[1] or "").lower().lstrip(".")
	allowed = [t.strip().lower().lstrip(".") for t in (s.allowed_file_types or "pdf").split(",") if t.strip()]
	if ext not in allowed:
		frappe.throw(_("Allowed file types: {0}").format(", ".join(allowed)))
	try:
		raw = filedata.split(",", 1)[1] if "," in (filedata or "")[:100] else filedata
		content = base64.b64decode(raw, validate=True)
	except Exception:
		frappe.throw(_("The file could not be read. Please try again."))
	max_bytes = (cint(s.max_upload_size_mb) or 5) * 1024 * 1024
	if not content or len(content) > max_bytes:
		frappe.throw(_("The file must be smaller than {0} MB.").format(cint(s.max_upload_size_mb) or 5))
	if ext in MAGIC and not content.startswith(MAGIC[ext]):
		frappe.throw(_("The file does not look like a valid {0}.").format(ext.upper()))

	from frappe.utils.file_manager import save_file

	# file names only from safe characters: document names like "Caste Certificate (SC / ST / OBC-NCL)" carry "/"
	label = (
		"class_xii_final"
		if row is None
		else re.sub(r"[^a-z0-9]+", "_", document_type.lower()).strip("_")[:40]
	)
	admit = re.sub(r"[^A-Za-z0-9]+", "", c.admit_card_number or "")[:20] or "clat"
	fname = f"{admit}_{label}.{ext}"
	old_url = c.class_xii_final_marksheet if row is None else row.file
	try:
		f = save_file(
			fname,
			content,
			CANDIDATE,
			c.name,
			is_private=1,
			df="class_xii_final_marksheet" if row is None else None,
		)
	except frappe.ValidationError:
		raise
	except Exception:
		# e.g. a damaged PDF that Frappe's file checks cannot parse
		frappe.throw(_("The file could not be read. Please upload a clear, undamaged copy."))

	if row is None:
		c.class_xii_final_marksheet = f.file_url
		c.add_comment("Info", _("Candidate uploaded the Class XII marksheet. Verify and mark it Received."))
	else:
		row.file = f.file_url
		row.uploaded_on = now_datetime()
		row.verification_status = "Pending"
	c.save_as_system()
	if old_url and old_url != f.file_url:
		_remove_file(c.name, old_url)
	return {"file_name": _file_name(f.file_url)}


VIEW_TYPES = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=60, seconds=60)
def view_document(token: str, document_type: str, download: int = 0):
	"""Open one of the candidate's own uploads in the browser (files are private, so the portal
	serves them after checking the token). Only files attached to this candidate, only PDF/JPG/PNG."""
	c = _candidate(token)
	if document_type == XII_FINAL:
		url = c.class_xii_final_marksheet
	else:
		row = next((d for d in c.documents if d.document_type == document_type), None)
		url = row.file if row else None
	if not url:
		frappe.throw(_("This document has not been uploaded."), frappe.DoesNotExistError)
	file_name = frappe.db.get_value(
		"File", {"file_url": url, "attached_to_doctype": CANDIDATE, "attached_to_name": c.name}, "name"
	)
	ext = (os.path.splitext(url)[1] or "").lower().lstrip(".")
	if not file_name or ext not in VIEW_TYPES:
		frappe.throw(_("This document cannot be shown."), frappe.DoesNotExistError)
	# raw bytes: File.get_content() would try to decode a PDF/image as text. The path is the stored File
	# attached to this candidate (not user input), and get_full_path() keeps it inside the site's files.
	path = frappe.get_doc("File", file_name).get_full_path()
	with open(path, "rb") as fh:  # nosemgrep: frappe-security-file-traversal
		content = fh.read()
	frappe.response.filename = os.path.basename(url)
	frappe.response.filecontent = content
	frappe.response.content_type = VIEW_TYPES[ext]
	frappe.response.display_content_as = "attachment" if cint(download) else "inline"
	frappe.response.type = "download"


def _remove_file(candidate_name, url):
	for name in frappe.get_all(
		"File",
		{"file_url": url, "attached_to_doctype": CANDIDATE, "attached_to_name": candidate_name},
		pluck="name",
	):
		# replaced upload of this candidate only (Guest has no File delete permission)
		frappe.delete_doc("File", name, ignore_permissions=True, force=True)


# ---------------------------------------------------------------------- payment


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=10, seconds=60)
def create_fee_order(token: str):
	c = _candidate(token)
	from slcm.admission.clat.payment import create_order

	return create_order(c)


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=20, seconds=60)
def verify_fee_payment(token: str, razorpay_payment_id: str, razorpay_order_id: str, razorpay_signature: str):
	c = _candidate(token)
	from slcm.admission.clat.payment import verify_payment

	for v in (razorpay_payment_id, razorpay_order_id, razorpay_signature):
		if not isinstance(v, str) or not re.match(r"^[A-Za-z0-9_]{6,128}$", v):
			frappe.throw(_("Invalid payment response."))
	return verify_payment(c, razorpay_payment_id, razorpay_order_id, razorpay_signature)
