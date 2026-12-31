# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Candidate portal API (/clat-admission).

Candidates log in with their CLAT Admit Card Number and a password. The first time, a one-hour
link to set the password is mailed to the email registered with CLAT (the Consortium list), which
proves who they are; a forgotten password is reset the same way, or by the office
(Portal → Reset Portal Password). The Date of Birth is asked in the application form instead. Passwords are hashed in __Auth like Frappe's own.

A login returns a random 256-bit session token (kept in the browser tab's sessionStorage, sent
with every call; 4 hours, renewed on use). Every endpoint is Guest, resolves the candidate only
from that session, is rate-limited per IP, and returns or changes only that candidate's own
form fields. Five failed attempts on one admit card lock it for 15 minutes. Error messages never
say whether an admit card exists.
The guest endpoints below carry `# nosemgrep` (guest-whitelisted-method) after this review.
"""

import base64
import hashlib
import os
import re
import secrets

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_to_date, cint, flt, get_datetime, getdate, now_datetime
from frappe.utils.password import check_password, remove_encrypted_password, update_password

from slcm.admission.clat import (
	CANDIDATE,
	CONCENTRATION_FIELDS,
	ROUND,
	XII_FINAL_LABEL,
	consortium_locked_fields,
	get_settings,
	programme_of,
)

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{30,64}$")
# documents made of several certificates: the candidate combines them into one PDF (2026-12-21)
PDF_ONLY = ("Karnataka Study Certificate",)
XII_APPEARING = "Appearing (Declaration)"
LLB_AWAITING = "Awaiting Result (Undertaking)"  # LL.M.: Annexure-I declaration (2026-12-21)

# Fields the candidate may fill. Allotment data from the Consortium (name, admit card, rank,
# category, email) and every office field stay read-only; so do the form fields the Consortium
# list gave (gender, mobiles: consortium_locked_fields). The date of birth is the candidate's to give.
FORM_FIELDS = (
	"gender",
	"date_of_birth",
	"dob_on_class_x_marksheet",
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
	"father_deceased",
	"mother_name",
	"mother_mobile",
	"mother_email",
	"mother_occupation",
	"mother_deceased",
	"parents_unavailable",
	"guardian_name",
	"guardian_mobile",
	"guardian_email",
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
	"llb_degree",
	"llb_college",
	"llb_university",
	"llb_city",
	"llb_year",
	"llb_percentage",
	"llb_certificate_type",
	*CONCENTRATION_FIELDS,
	"previous_counselling_fee_details",
	"applied_pm_vidyalaxmi",
	"decl_information_accurate",
	"decl_share_information",
	"decl_receive_communications",
	"decl_withdrawal_conditions",
)
REQUIRED_ON_SUBMIT = (
	"gender",
	"date_of_birth",
	"dob_on_class_x_marksheet",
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
# both parents are required; a guardian instead only when both parents' details are unavailable.
# (The local guardian, guardian_address, is collected later by the office, not on the portal.)
PARENT_FIELDS = (
	"father_name",
	"father_mobile",
	"father_email",
	"mother_name",
	"mother_mobile",
	"mother_email",
)
GUARDIAN_FIELDS = ("guardian_name", "guardian_mobile", "guardian_email")
REQUIRED_PG = (
	"llb_status",
	"llb_degree",
	"llb_college",
	"llb_university",
	"llb_year",
	*CONCENTRATION_FIELDS,
)
# only for a completed LL.B. (an awaited result has no marks or certificate yet)
REQUIRED_PG_COMPLETED = ("llb_percentage", "llb_certificate_type")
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


# A login ends after the idle limit without use (sliding) or the total limit after it began, whichever
# comes first. 2026-12-28: was 4 hours idle and cache-only, so `bench build` (which empties the cache)
# and Redis restarts logged every candidate out; the session now also lives in CLAT Portal Session.
# Both limits are set in CLAT Admission Settings (Candidate portal login); these are the defaults and
# the allowed ranges, also used by the Settings controller.
SESSION_IDLE_HOURS = (24, 1, 168)  # default, min, max
SESSION_MAX_DAYS = (7, 1, 30)
SESSION = "CLAT Portal Session"
LAST_SEEN_EVERY = 10 * 60  # write last_seen at most this often (POST requests only)
RESET_TTL = 3600
LOCK_AFTER = 5
LOCK_SECONDS = 15 * 60
PASSWORD_FIELD = "portal_password"
CLOSED = ("Withdrawn", "Cancelled", "Rejected")
BAD_LOGIN = "The admit card number or password is not correct."


def _session_key(token: str) -> str:
	return f"clat_portal_session:{token}"


def _token_hash(token: str) -> str:
	"""The CLAT Portal Session name: the token's SHA-256, so the table holds nothing to log in with."""
	return hashlib.sha256(token.encode()).hexdigest()


def _end_session(token: str):
	frappe.cache.delete_value(_session_key(token))
	frappe.db.delete(SESSION, {"name": _token_hash(token)})


def _limit(value, default_min_max: tuple) -> int:
	default, low, high = default_min_max
	return min(max(cint(value) or default, low), high)


def session_limits() -> tuple[int, int]:
	"""(idle limit in seconds, total limit in days) from CLAT Admission Settings, within the allowed ranges
	(an empty or out-of-range value falls back / is clamped, so a bad value can never lock everyone out)."""
	s = get_settings()
	return (
		_limit(s.get("portal_session_idle_hours"), SESSION_IDLE_HOURS) * 3600,
		_limit(s.get("portal_session_max_days"), SESSION_MAX_DAYS),
	)


def _stored_session(token: str) -> dict | None:
	"""The session from the database when the cache lost it (bench build, Redis restart).
	Internal lookup: the caller proved the token; _candidate checks the limits."""
	row = frappe.db.get_value(
		SESSION, _token_hash(token), ["candidate", "issued_on", "last_seen"], as_dict=True
	)
	if not row:
		return None
	seen = str(row.last_seen or row.issued_on)
	return {"name": row.candidate, "issued": str(row.issued_on), "seen": seen, "saved": seen}


def _expired(sess: dict) -> bool:
	"""Past the idle or the total limit, as set now in Settings (a change applies to every session)."""
	idle, max_days = session_limits()
	now = now_datetime()
	issued = get_datetime(sess["issued"])
	seen = get_datetime(sess.get("seen") or sess["issued"])
	return (now - seen).total_seconds() >= idle or now >= add_to_date(issued, days=max_days)


def _touch(token: str, sess: dict):
	"""Sliding expiry: "seen" in the cache entry on every request; the database row (last_seen) at most
	every LAST_SEEN_EVERY, and only on POST requests, which commit (GET requests do not)."""
	now = now_datetime()
	sess = {**sess, "seen": str(now)}
	if frappe.request and frappe.request.method == "POST":
		saved = get_datetime(sess.get("saved") or sess["issued"])
		if (now - saved).total_seconds() >= LAST_SEEN_EVERY:
			frappe.db.set_value(SESSION, _token_hash(token), "last_seen", now, update_modified=False)
			sess["saved"] = str(now)
	frappe.cache.set_value(_session_key(token), sess, expires_in_sec=session_limits()[0])


def _candidate(token: str):
	"""The candidate of a live portal session (token = the session token from a login)."""
	ended = _("Your session has ended. Please log in again.")
	if not isinstance(token, str) or not TOKEN_RE.match(token or ""):
		frappe.throw(ended, frappe.PermissionError)
	sess = frappe.cache.get_value(_session_key(token)) or _stored_session(token)
	if not sess or not frappe.db.exists(CANDIDATE, sess.get("name")):
		frappe.throw(ended, frappe.PermissionError)
	if _expired(sess):
		_end_session(token)
		frappe.throw(ended, frappe.PermissionError)
	c = frappe.get_doc(CANDIDATE, sess["name"])
	# a password reset (by the candidate or the office) ends every older session
	if not c.portal_password_set_on or get_datetime(sess["issued"]) < get_datetime(c.portal_password_set_on):
		_end_session(token)
		frappe.throw(ended, frappe.PermissionError)
	_touch(token, sess)
	return c


def _clean_admit(admit_card_number) -> str:
	admit = str(admit_card_number or "").strip()
	if not re.match(r"^[A-Za-z0-9/-]{4,30}$", admit):
		frappe.throw(_(BAD_LOGIN), frappe.AuthenticationError)
	return admit


def _records(admit: str) -> list:
	"""Every candidate record of one admit card (a candidate can be allotted in several rounds),
	newest first. Login logic runs as Guest, so this is an internal lookup."""
	return frappe.get_all(
		CANDIDATE,
		filters={"admit_card_number": admit},
		fields=["name", "status", "date_of_birth", "email", "candidate_name", "portal_password_set_on"],
		order_by="creation desc",
	)


def _current(records: list):
	"""The record the portal opens: the newest one still in process, else the newest."""
	return next((r for r in records if r.status not in CLOSED), records[0] if records else None)


def _fail_key(admit: str) -> str:
	return f"clat_portal_fail:{admit}"


def _check_lock(admit: str):
	if cint(frappe.cache.get_value(_fail_key(admit))) >= LOCK_AFTER:
		frappe.throw(_("Too many attempts. Please try again in 15 minutes."), frappe.AuthenticationError)


def _failed(admit: str, message: str):
	frappe.cache.set_value(
		_fail_key(admit), cint(frappe.cache.get_value(_fail_key(admit))) + 1, expires_in_sec=LOCK_SECONDS
	)
	frappe.throw(_(message), frappe.AuthenticationError)


def _validate_new_password(pwd, admit: str):
	if not isinstance(pwd, str) or not 8 <= len(pwd) <= 128:
		frappe.throw(_("The password must be 8 to 128 characters long."))
	if not (re.search(r"[A-Za-z]", pwd) and re.search(r"[0-9]", pwd)):
		frappe.throw(_("The password must contain both letters and numbers."))
	if admit in pwd:
		frappe.throw(_("The password must not contain your admit card number."))


def _set_password(admit: str, pwd: str):
	"""Hash the password onto every record of this admit card; older sessions end."""
	stamp = now_datetime()
	for r in _records(admit):
		update_password(r.name, pwd, doctype=CANDIDATE, fieldname=PASSWORD_FIELD)
		# system action from the Guest portal: stamp only, no controller run
		frappe.db.set_value(CANDIDATE, r.name, "portal_password_set_on", stamp, update_modified=False)
		frappe.db.delete(SESSION, {"candidate": r.name})  # their cache entries fail the issued check


def _start_session(name: str) -> dict:
	token = secrets.token_urlsafe(32)
	now = now_datetime()
	# system action from the Guest portal (login / password set): candidates have no desk access
	frappe.get_doc(
		{
			"doctype": SESSION,
			"session_key": _token_hash(token),
			"candidate": name,
			"issued_on": now,
			"last_seen": now,
		}
	).insert(ignore_permissions=True)
	frappe.cache.set_value(
		_session_key(token),
		{"name": name, "issued": str(now), "seen": str(now), "saved": str(now)},
		expires_in_sec=session_limits()[0],
	)
	frappe.db.set_value(CANDIDATE, name, "portal_last_login", now, update_modified=False)
	return {"token": token}


def office_set_portal_password(admit: str, pwd: str):
	"""Office: set a known password on every record of this admit card, with no mail. Same rules
	as the candidate's own password; their older sessions end and a login lock is lifted.
	Callers check who may do this (clat_admission_candidate.check_set_portal_password)."""
	admit = str(admit or "").strip()
	if not admit or not _records(admit):
		frappe.throw(_("No CLAT candidate has the admit card number {0}.").format(admit))
	_validate_new_password(pwd, admit)
	_set_password(admit, pwd)
	frappe.cache.delete_value(_fail_key(admit))


def clear_portal_password(admit: str):
	"""Office reset: at the next visit the candidate gets a link by mail to set a new password."""
	for r in _records(admit):
		remove_encrypted_password(CANDIDATE, r.name, fieldname=PASSWORD_FIELD)
		frappe.db.set_value(CANDIDATE, r.name, "portal_password_set_on", None, update_modified=False)


# ---------------------------------------------------------------------- login


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=20, seconds=60)
def check_admit_card(admit_card_number: str):
	"""Step 1 of the login page: does this admit card ask for a password or for first-time setup?
	An unknown admit card gets the same answer as a new one ("first"), so this step does not
	say whether an admit card exists unless its candidate has already set a password."""
	admit = _clean_admit(admit_card_number)
	_check_lock(admit)
	has_password = any(r.portal_password_set_on for r in _records(admit))
	return {"next": "password" if has_password else "first"}


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=10, seconds=60)
def login(admit_card_number: str, password: str):
	admit = _clean_admit(admit_card_number)
	_check_lock(admit)
	records = _records(admit)
	if not isinstance(password, str) or not password or len(password) > 128:
		_failed(admit, BAD_LOGIN)
	matched = None
	for r in records:
		if not r.portal_password_set_on:
			continue
		try:
			check_password(
				r.name, password, doctype=CANDIDATE, fieldname=PASSWORD_FIELD, delete_tracker_cache=False
			)
			matched = r
			break
		except frappe.AuthenticationError:
			continue
	if not matched:
		_failed(admit, BAD_LOGIN)
	frappe.cache.delete_value(_fail_key(admit))
	current = _current(records)
	if not current.portal_password_set_on:
		# allotted again in a later round: carry the password over to the new record
		_set_password(admit, password)
	return _start_session(current.name)


FIRST_LINK_GAP = 120  # seconds between two set-password mails for one admit card


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=3, seconds=60)
def request_first_login_link(admit_card_number: str):
	"""First visit: mail a one-hour link to set the password to the email registered with CLAT.
	Getting the mail proves who the candidate is (admit card numbers are easy to guess). The reply
	is the same whatever the admit card, so the form cannot be used to find admit card numbers;
	one mail per admit card every FIRST_LINK_GAP seconds."""
	reply = _(
		"If this admit card is on the CLAT allotment list, we have sent a link to set your password "
		"to the email registered with CLAT. The link works for one hour. If it does not arrive in a "
		"few minutes, check your spam folder or write to the Admissions Office."
	)
	try:
		admit = _clean_admit(admit_card_number)
	except frappe.AuthenticationError:
		return reply
	records = _records(admit)
	current = _current(records)
	# a candidate with a password logs in with it (or uses Forgot password)
	if not current or not current.email or any(r.portal_password_set_on for r in records):
		return reply
	gap_key = f"clat_portal_first_link:{admit}"
	if frappe.cache.get_value(gap_key):
		return reply
	frappe.cache.set_value(gap_key, 1, expires_in_sec=FIRST_LINK_GAP)
	token = secrets.token_urlsafe(32)
	frappe.cache.set_value(f"clat_portal_reset:{token}", admit, expires_in_sec=RESET_TTL)
	from slcm.admission.clat import portal_url
	from slcm.admission.clat.mailer import send_portal_reset_mail

	send_portal_reset_mail(current, f"{portal_url()}?reset={token}", first=True)
	return reply


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=3, seconds=60)
def request_password_reset(admit_card_number: str):
	"""Mail a one-hour reset link to the registered email. The reply is the same whether or not
	the admit card exists, so the form cannot be used to find admit card numbers."""
	reply = _(
		"If this admit card has a portal password, a reset link has been sent to the email "
		"registered with CLAT. The link works for one hour."
	)
	try:
		admit = _clean_admit(admit_card_number)
	except frappe.AuthenticationError:
		return reply
	records = _records(admit)
	current = _current(records)
	if not current or not current.email or not any(r.portal_password_set_on for r in records):
		return reply
	token = secrets.token_urlsafe(32)
	frappe.cache.set_value(f"clat_portal_reset:{token}", admit, expires_in_sec=RESET_TTL)
	from slcm.admission.clat import portal_url
	from slcm.admission.clat.mailer import send_portal_reset_mail

	send_portal_reset_mail(current, f"{portal_url()}?reset={token}")
	return reply


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=5, seconds=60)
def reset_password(reset_token: str, new_password: str):
	if not isinstance(reset_token, str) or not TOKEN_RE.match(reset_token):
		frappe.throw(_("This reset link is not valid or has expired."), frappe.AuthenticationError)
	key = f"clat_portal_reset:{reset_token}"
	admit = frappe.cache.get_value(key)
	current = _current(_records(admit)) if admit else None
	if not current:
		frappe.throw(_("This reset link is not valid or has expired."), frappe.AuthenticationError)
	_validate_new_password(new_password, admit)
	frappe.cache.delete_value(key)  # one use only
	frappe.cache.delete_value(_fail_key(admit))
	_set_password(admit, new_password)
	return _start_session(current.name)


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=30, seconds=60)
def logout(token: str):
	if isinstance(token, str) and TOKEN_RE.match(token):
		_end_session(token)
	return True


def delete_expired_sessions():
	"""Daily (scheduler.daily): drop logins past the total limit, or idle for longer than the idle limit
	(last_seen is written at most every LAST_SEEN_EVERY, so it can lag the cache by that much)."""
	idle, max_days = session_limits()
	now = now_datetime()
	frappe.db.delete(SESSION, {"issued_on": ["<", add_to_date(now, days=-max_days)]})
	frappe.db.delete(SESSION, {"last_seen": ["<", add_to_date(now, seconds=-(idle + LAST_SEEN_EVERY))]})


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


def portal_status(candidate) -> str:
	"""The stage the candidate sees. Correction Review is internal (a verifier's request waiting for the
	second check): the candidate still sees the stage before it."""
	if candidate.status == "Correction Review":
		return candidate.status_before_review or (
			"Interview Scheduled" if candidate.interview_date else "Form Submitted"
		)
	return candidate.status


def _corrections_only(candidate) -> bool:
	"""Submitted, then sent back by the office: only the documents sent back may change."""
	from slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate import late_correction_open

	return bool(candidate.form_submitted_on) and (
		candidate.status == "Returned for Correction" or late_correction_open(candidate)
	)


def _sent_back(candidate) -> bool:
	"""The office's correction request (text and deadline) is shown to the candidate."""
	from slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate import late_correction_open

	return candidate.status == "Returned for Correction" or late_correction_open(candidate)


def _can_reupload(candidate, row) -> bool:
	if not _corrections_only(candidate):
		return True
	if any(d.correction_requested for d in candidate.documents):
		return bool(row.correction_requested)
	# no row marked (sent back before rows were marked): the ones returned for correction; with free text only, any
	if any(d.verification_status == "Returned for Correction" for d in candidate.documents):
		return row.verification_status == "Returned for Correction"
	return True


def _can_change_form(candidate) -> bool:
	"""The candidate can still change the form's fields (not only re-upload sent-back documents)."""
	return _is_open(
		candidate, frappe.get_cached_doc(ROUND, candidate.admission_round)
	) and not _corrections_only(candidate)


def _require_open(candidate):
	if not _is_open(candidate, frappe.get_cached_doc(ROUND, candidate.admission_round)):
		frappe.throw(_("The form is closed. Please write to the Admissions Office if you need a change."))


def _quick_links(c, s) -> dict:
	p = programme_of(c) or frappe._dict()
	return {
		"programme_name": p.programme_name or "",
		"admission_info_url": p.get("admission_info_url") or s.faq_url or "",
		"fee_details_url": p.fee_details_url or "",
		"aid_form_url": p.financial_aid_form_url or s.financial_aid_form_url or "",
		"aid_policy_url": s.get("aid_policy_url") or "",
		"aid_faq_url": s.get("aid_faq_url") or "",
	}


def _file_name(url):
	return os.path.basename(url or "")


# ---------------------------------------------------------------------- read


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])  # nosemgrep
@rate_limit(limit=60, seconds=60)
def get_portal_data(token: str):
	c = _candidate(token)
	r = frappe.get_cached_doc(ROUND, c.admission_round)
	s = get_settings()
	from slcm.admission.clat.field_changes import portal_field_changes
	from slcm.admission.clat.payment import payment_window
	from slcm.admission.clat.undertakings import portal_undertakings

	can_pay, pay_reason = payment_window(c)
	offline = _offline_position(c)
	data = {
		"candidate": {f: c.get(f) for f in FORM_FIELDS},
		# given by the Consortium: shown greyed out, not editable (save_form ignores them)
		"locked_fields": consortium_locked_fields(c),
		# asking to change a locked field (Change requests tab; field_changes.py)
		"field_changes": portal_field_changes(c, _can_change_form(c)),
		"profile": {
			"candidate_name": c.candidate_name,
			"admit_card_number": c.admit_card_number,
			"application_number": c.application_number,
			"clat_rank": c.clat_rank,
			"email": c.email,
			"category": c.category,
			"allotted_category": c.allotted_category,
			"seat_reservation": c.seat_reservation,
			"is_pwd": c.is_pwd,
			"is_karnataka_student": c.is_karnataka_student,
			"programme_level": c.programme_level,
			"programme_name": _programme_name(c),
			"status": portal_status(c),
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
				"can_remove": _can_remove(c, d, can_change),
				"is_mandatory": d.is_mandatory,
				"guidance": d.guidance,
				"pdf_only": d.document_type in PDF_ONLY,
				"uploaded": bool(d.file),
				"file_name": _file_name(d.file),
				# a verifier's Not Verified is internal until the second check approves it
				"verification_status": "Pending"
				if d.verification_status == "Not Verified"
				else d.verification_status,
				# the office's note is shown to the candidate only for a document sent back as Returned for Correction
				"remarks": d.remarks if d.verification_status == "Returned for Correction" else None,
				# in correction mode only the documents sent back can be replaced
				"can_upload": _can_reupload(c, d),
				"sent_back": _corrections_only(c) and _can_reupload(c, d),
			}
			for can_change in [_can_change_form(c)]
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
			"clat_year": r.clat_year,
		},
		"editable": _is_open(c, r),
		"deficiency": c.deficiency_details if _sent_back(c) else None,
		"correction_deadline": c.correction_deadline if _sent_back(c) else None,
		# corrections sent back in and waiting for the office's check (status back in the verification queue)
		"corrections_submitted": bool(
			c.status in ("Form Submitted", "Interview Scheduled")
			and c.deficiency_details
			and c.document_verification_status == "Pending"
		),
		"interview": {
			"date": c.interview_date,
			"time": c.interview_time,
			"start": str(c.interview_start_time or "")[:5] or None,
			"end": str(c.interview_end_time or "")[:5] or None,
			"platform": s.meeting_platform or "Zoom",
			"meeting_link": c.meeting_link,
			"meeting_id": c.meeting_id,
			"passcode": c.meeting_passcode,
			"status": c.interview_status,
		}
		if c.interview_date
		and c.status in ("Interview Scheduled", "Correction Review", "Returned for Correction")
		else None,
		"reporting": _reporting(c, r)
		if c.status in ("Fee Paid", "Admission Confirmed", "Enrolled")
		else None,
		"fee": {
			"status": c.university_fee_status,
			"total_fee": c.total_fee,
			"housing_fee": c.housing_fee,
			"accommodation": c.hostel_required,
			"stage_open": c.status in ("Fee Pending", "Fee Paid", "Admission Confirmed", "Enrolled"),
			"less_counselling_fee": c.less_counselling_fee,
			"less_confirmation_fee": c.less_confirmation_fee,
			"less_financial_aid": c.less_financial_aid,
			# University Financial Aid fee waiver, shown against its own component
			"aid": {"tuition_fee": c.less_aid_tuition_fee, "housing_fee": c.less_aid_housing_fee},
			"net_fee_payable": c.net_fee_payable,
			"paid_amount": c.fee_paid_amount,
			"paid_on": c.fee_paid_on,
			"reference": c.payment_reference,
			"can_pay": can_pay,
			"reason": pay_reason,
			"attempts": _payment_attempts(c.name),
			"offline_payments": _offline_payments(c.name),
			"offline": offline,
			"can_submit_offline": _can_submit_offline(c, offline),
			"receipt": c.university_fee_status == "Paid",
			# the Electronic Fee Receipt of the fee as a whole (online, or recorded by Finance); a fee paid
			# by bank transfers has one per transfer instead (offline_payments[].receipt_number)
			"e_receipt": c.university_fee_status == "Paid" and not _paid_by_transfers(c),
			"receipt_number": c.receipt_number,
			"certificate": bool(c.total_fee),
			"components": {
				"admission_fee": c.admission_fee,
				"tuition_fee": c.tuition_fee,
				"housing_fee": c.housing_fee,
				"refundable_deposit": c.refundable_deposit,
			},
		}
		if c.status not in ("Withdrawn", "Cancelled", "Rejected")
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
			# Helpdesk → Useful links. Only the public Financial Aid information page: the financial
			# aid application form stays with the office (mails only).
			"faq_url": s.faq_url,
			"financial_aid_url": s.financial_aid_policy_url,
			"fee_details_url": (programme_of(c) or frappe._dict()).fee_details_url,
		},
		# Overview → Quick links: the candidate's programme pages and financial aid (empty = no card,
		# except the aid form, whose card says it opens soon until the office sets it)
		"quick_links": _quick_links(c, s),
		"upload": {
			"max_mb": cint(s.max_upload_size_mb) or 5,
			"types": [
				t.strip().lower().lstrip(".") for t in (s.allowed_file_types or "pdf").split(",") if t.strip()
			],
		},
		"undertakings": portal_undertakings(c),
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

	locked = consortium_locked_fields(c)
	values = {f: data.get(f) for f in FORM_FIELDS if f in data and f not in locked}
	if c.programme_level != "PG":
		for f in CONCENTRATION_FIELDS:  # LLM only
			values.pop(f, None)
	from slcm.admission.clat.form_rules import clean_and_validate

	values = clean_and_validate(values, c)  # field formats (PIN code, mobiles, ID number, years, …)
	for f in DECLARATIONS:
		if f in values:
			values[f] = 1 if cint(values[f]) else 0
	for f in ("class_x_year", "class_xii_year", "llb_year"):
		if values.get(f) not in (None, ""):
			values[f] = cint(values[f])
	for f, v in list(values.items()):
		if isinstance(v, str):
			values[f] = v.strip()[:500]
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


def _programme_name(c) -> str:
	"""The candidate's programme as candidates see it (CLAT Programme → Programme Name in Mails)."""
	p = programme_of(c)
	return (p.programme_name or p.name) if p else ""


def _validate_submission(c):
	missing = [c.meta.get_label(f) for f in REQUIRED_ON_SUBMIT if not c.get(f)]
	if c.programme_level == "PG":
		missing += [c.meta.get_label(f) for f in REQUIRED_PG if not c.get(f)]
		if c.llb_status != LLB_AWAITING:
			missing += [c.meta.get_label(f) for f in REQUIRED_PG_COMPLETED if not c.get(f)]
		if c.llb_status != LLB_AWAITING and c.llb_year and cint(c.llb_year) > now_datetime().year:
			frappe.throw(
				_(
					"The LLB year of completion cannot be in the future. If your LL.B. result is awaited, choose "
					"{0} under LL.B. result and upload the Annexure-I declaration."
				).format(_(LLB_AWAITING))
			)
	if c.class_xii_status == "Passed" and not c.class_xii_board:
		missing.append(c.meta.get_label("class_xii_board"))
	family = GUARDIAN_FIELDS if c.parents_unavailable == "Yes" else PARENT_FIELDS
	# A deceased parent's mobile and email are not asked, only the name (LL.M. 2026-12-21, BA LLB 2026-12-28)
	family = tuple(
		f
		for f in family
		if not (f.endswith(("_mobile", "_email")) and c.get(f"{f.split('_')[0]}_deceased") == "Yes")
	)
	missing += [c.meta.get_label(f) for f in family if not c.get(f)]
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


def save_candidate_file(c, fname: str, content: bytes, field: str | None = None):
	"""Store an upload as a private File of its own, attached to the candidate."""
	try:
		# Every upload is a file of its own, attached to this candidate (audit trail: each version
		# keeps its own name). Not file_manager.save_file: that reuses the URL of any file with the
		# same content, and then refuses the Guest access to it when it is another candidate's.
		f = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": fname,
				"attached_to_doctype": CANDIDATE,
				"attached_to_name": c.name,
				"attached_to_field": field,
				"is_private": 1,
				"content": content,  # without it Frappe takes the File for a remote link
			}
		)
		f.flags.new_file = True
		f.save_file(content=content, ignore_existing_file_check=True)
		frappe.db.after_rollback.add(f.on_rollback)  # a failed save removes the written file
		f.flags.copy_from_existing_file = True  # written above: insert only records it
		f.insert(ignore_permissions=True)  # the candidate (Guest) uploads to their own record
	except frappe.ValidationError:
		raise
	except Exception:
		# e.g. a damaged PDF that Frappe's file checks cannot parse
		frappe.throw(_("The file could not be read. Please upload a clear, undamaged copy."))
	return f


def _read_upload(s, filename, filedata) -> tuple[str, bytes]:
	"""Check an upload from the portal (type, size, content) and return (extension, bytes)."""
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
	return ext, content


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

	ext, content = _read_upload(s, filename, filedata)
	if row and row.document_type in PDF_ONLY and ext != "pdf":
		frappe.throw(_("Combine all your study certificates into one PDF and upload that one file."))

	# file names only from safe characters: document names like "Caste Certificate (SC / ST / OBC-NCL)" carry "/"
	label = (
		"class_xii_final"
		if row is None
		else re.sub(r"[^a-z0-9]+", "_", document_type.lower()).strip("_")[:40]
	)
	admit = re.sub(r"[^A-Za-z0-9]+", "", c.admit_card_number or "")[:20] or "clat"
	# a re-upload never replaces the earlier file: it gets its own name (…_v2) and the earlier one
	# moves to Earlier Uploads on save (CLATAdmissionCandidate._keep_replaced_files)
	history_type = XII_FINAL_LABEL if row is None else document_type
	earlier = sum(1 for h in c.document_history if h.document_type == history_type)
	has_file = bool(c.class_xii_final_marksheet if row is None else row.file)
	version = earlier + 1 + int(has_file)
	fname = f"{admit}_{label}{f'_v{version}' if version > 1 else ''}.{ext}"
	f = save_candidate_file(c, fname, content, "class_xii_final_marksheet" if row is None else None)

	if row is None:
		c.class_xii_final_marksheet = f.file_url
		c.add_comment("Info", _("Candidate uploaded the Class XII marksheet. Verify and mark it Received."))
	else:
		row.file = f.file_url
		row.uploaded_on = now_datetime()
		row.verification_status = "Pending"
	c.save_as_system()
	return {"file_name": _file_name(f.file_url)}


def _can_remove(c, row, can_change: bool | None = None) -> bool:
	"""The candidate may take an upload back while the form can still change (before it is submitted,
	or after it when edits are allowed), but not one the office has verified, and not in correction
	mode (only a corrected copy can be uploaded there)."""
	if can_change is None:
		can_change = _can_change_form(c)
	return bool(can_change and row.file and row.verification_status != "Verified")


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=40, seconds=60)
def remove_document(token: str, document_type: str):
	"""Take an upload back (wrong file). The file is not deleted: it moves to Earlier Uploads, as a
	replaced one does (CLATAdmissionCandidate._keep_replaced_files), so the audit trail stays whole."""
	c = _candidate(token)
	_require_open(c)
	row = next((d for d in c.documents if d.document_type == document_type), None)
	if not row or not row.file:
		frappe.throw(_("This document has not been uploaded."))
	if not _can_remove(c, row):
		if row.verification_status == "Verified":
			frappe.throw(
				_("This document is already verified by the Admissions Office and cannot be removed.")
			)
		frappe.throw(_("Documents cannot be removed now. Upload a corrected copy instead."))
	row.file = None
	row.uploaded_on = None
	row.verification_status = "Pending"
	row.remarks = None
	c.add_comment("Info", _("Candidate removed the upload of {0}.").format(document_type))
	c.save_as_system()
	return get_portal_data(token)


OFFLINE = "CLAT Offline Payment"


def _offline_payments(candidate_name) -> list[dict]:
	"""The candidate's own offline payment submissions (no proof link: they uploaded it themselves)."""
	# internal: rows of this candidate only (the portal session is checked by the caller)
	return [
		{
			"name": r.name,
			"payment_date": r.payment_date,
			"utr": r.utr,
			"amount": r.amount,
			"bank_name": r.bank_name,
			"status": r.status,
			"remarks": r.office_remarks if r.status == "Rejected" else None,
			"submitted_on": r.submitted_on,
			# an approved transfer's own receipt (its Electronic Fee Receipt), part payments included
			"receipt_number": r.receipt_number if r.status == "Accepted" else None,
		}
		for r in frappe.get_all(
			OFFLINE,
			filters={"candidate": candidate_name},
			fields=[
				"name",
				"payment_date",
				"utr",
				"amount",
				"bank_name",
				"status",
				"office_remarks",
				"submitted_on",
				"receipt_number",
			],
			order_by="creation desc",
		)
	]


def _offline_position(c) -> dict:
	"""Bank transfers so far: accepted, awaiting approval, and how much more can still be sent. A fee
	can be paid in parts (e.g. an education loan paid out in instalments): each transfer is sent on
	its own; the fee is booked as paid when the accepted ones reach the Net Fee Payable."""
	from slcm.admission.doctype.clat_offline_payment.clat_offline_payment import offline_totals

	t = offline_totals(c.name)
	net = flt(c.net_fee_payable)
	return {
		"accepted": t["accepted"],
		"pending": t["pending"],
		"balance": max(net - t["accepted"], 0),
		"can_send": max(net - t["accepted"] - t["pending"], 0),
	}


def _can_submit_offline(c, position: dict | None = None) -> bool:
	"""Fee link sent and unpaid, and some of the fee not yet covered by transfers sent."""
	if c.status != "Fee Pending" or c.university_fee_status not in ("Pending", "Overdue"):
		return False
	return (position or _offline_position(c))["can_send"] >= 1


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=10, seconds=300)
def submit_offline_payment(token: str, data: dict | str, filename: str, filedata: str):
	"""Finance: a candidate who paid by bank transfer enters the payment details and the proof. The
	office checks them against the bank statement and accepts (fee booked) or rejects them."""
	c = _candidate(token)
	position = _offline_position(c)
	if not _can_submit_offline(c, position):
		frappe.throw(
			_(
				"Payment details can be sent while your University Fee is due and not yet covered by the transfers you sent."
			)
		)
	data = frappe.parse_json(data) if isinstance(data, str) else (data or {})
	if not isinstance(data, dict):
		frappe.throw(_("Invalid payment details."))
	# each transfer on its own; together they may not go over the fee
	if flt(data.get("amount")) > position["can_send"] + 0.5:
		frappe.throw(
			_(
				"The amount is more than the fee still to be covered ({0}). Enter the amount of this one transfer."
			).format(frappe.format_value(position["can_send"], {"fieldtype": "Currency", "options": "INR"}))
		)
	ext, content = _read_upload(get_settings(), filename, filedata)
	admit = re.sub(r"[^A-Za-z0-9]+", "", c.admit_card_number or "")[:20] or "clat"
	f = save_candidate_file(
		c, f"{admit}_offline_payment_proof_{frappe.generate_hash(length=6)}.{ext}", content
	)
	doc = frappe.get_doc(
		{
			"doctype": OFFLINE,
			"candidate": c.name,
			"payment_date": data.get("payment_date"),
			"utr": str(data.get("utr") or "")[:60],
			"amount": flt(data.get("amount")),
			"account_holder_name": str(data.get("account_holder_name") or "")[:140],
			"bank_name": str(data.get("bank_name") or "")[:140],
			"ifsc": str(data.get("ifsc") or "")[:20],
			"proof": f.file_url,
		}
	)
	doc.insert(ignore_permissions=True)  # the candidate (Guest) files their own payment details
	c.add_comment(
		"Info",
		_("Offline payment details submitted (UTR {0}). Check and accept them: {1}.").format(
			doc.utr, doc.name
		),
	)
	return get_portal_data(token)


VIEW_TYPES = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=60, seconds=60)
def view_document(token: str, document_type: str, download: int = 0):
	"""Open one of the candidate's own uploads in the browser (files are private, so the portal
	serves them after checking the token). Only files attached to this candidate, only PDF/JPG/PNG."""
	try:
		c = _candidate(token)
	except frappe.PermissionError:
		# opened as a link (new tab): an ended session goes to the login page, not a bare 403 page
		frappe.clear_messages()
		frappe.local.response["type"] = "redirect"
		frappe.local.response["location"] = "/clat-admission"
		return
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


# ---------------------------------------------------------------------- payment


def _reporting(c, round_doc) -> dict:
	"""Reporting Day for the candidate: when, where, what to bring, and the outcome once reported."""
	if c.programme_level == "PG":
		stay = (
			_("Off-campus accommodation, only if available (the application process is notified later)")
			if c.hostel_required == "Yes" and c.accommodation_eligible
			else _("Not opted")
		)
	elif c.is_bengaluru_resident == "Yes" or not c.accommodation_eligible:
		stay = _("Not provided: your CLAT Admit Card shows a Bengaluru address")
	else:
		stay = _("Residential accommodation on campus") if c.hostel_required == "Yes" else _("Not opted")
	return {
		"date": round_doc.reporting_date,
		"venue": round_doc.reporting_venue or get_settings().university_name,
		"orientation": round_doc.orientation_date,
		"accommodation": stay,
		"bring": [d.document_type for d in c.documents if d.file],
		"reported_on": c.reported_on,
		"parent": c.reporting_parent_name,
		"relation": c.reporting_parent_relation,
		"student": c.student,
		"xii_pending": c.class_xii_compliance == "Pending",
	}


def _payment_attempts(candidate_name) -> list[dict]:
	"""The candidate's own online payment attempts, newest first (internal read for the session's
	candidate only)."""
	rows = frappe.get_all(
		"SLCM Payment Request",
		filters={"reference_doctype": CANDIDATE, "reference_name": candidate_name},
		fields=[
			"name",
			"creation",
			"amount",
			"status",
			"docstatus",
			"gateway_status",
			"razorpay_payment_id",
			"gateway_payment_id",
			"failure_message",
			"paid_on",
		],
		order_by="creation desc",
		limit_page_length=10,
	)
	return [
		{
			"reference": r.name,
			"on": r.paid_on or r.creation,
			"amount": r.amount,
			"status": "Paid"
			if r.status == "Paid"
			else "Failed"
			if r.status == "Failed"
			else "Cancelled"
			if r.status == "Cancelled" or r.docstatus == 2  # cancelled when the candidate tried again
			else "Pending",
			"payment_id": r.razorpay_payment_id or r.gateway_payment_id,
			"message": (r.failure_message or "")[:200] if r.status == "Failed" else None,
		}
		for r in rows
	]


# fee PDFs a candidate can download from the portal (receipt.FORMATS keys)
PORTAL_FEE_DOCUMENTS = ("receipt", "certificate", "e_receipt")


def _paid_by_transfers(c) -> bool:
	from slcm.admission.clat.receipt import paid_by_transfers

	return paid_by_transfers(c)


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=20, seconds=60)
def download_receipt(token: str, kind: str = "receipt", payment: str | None = None):
	"""The candidate's own fee PDF, offered with the payment it belongs to: the Fee Receipt once the fee
	is paid (kind receipt), the Fee Structure (kind certificate) whenever their fee is worked out, and
	the Electronic Fee Receipt of each payment (kind e_receipt): with `payment`, one of their own
	approved bank transfers (part payments included); without, the online payment of a paid fee."""
	c = _candidate(token)
	from slcm.admission.clat.receipt import (
		payment_receipt_file_name,
		payment_receipt_pdf,
		receipt_file_name,
		receipt_pdf,
	)

	if kind not in PORTAL_FEE_DOCUMENTS:
		frappe.throw(_("Unknown fee document."))
	if payment:
		if kind != "e_receipt" or not isinstance(payment, str):
			frappe.throw(_("Unknown fee document."))
		# only the candidate's own approved transfers
		name = frappe.db.get_value(OFFLINE, {"name": payment, "candidate": c.name, "status": "Accepted"})
		if not name:
			frappe.throw(_("This bank transfer has no receipt."), frappe.DoesNotExistError)
		pay = frappe.get_doc(OFFLINE, name)
		frappe.response.filename = payment_receipt_file_name(c, pay)
		frappe.response.filecontent = payment_receipt_pdf(c, pay)
	else:
		if kind == "e_receipt" and _paid_by_transfers(c):
			# each transfer has its own receipt: there is none for the fee as a whole
			frappe.throw(_("Download the receipt of each bank transfer."))
		frappe.response.filename = receipt_file_name(c, kind)
		frappe.response.filecontent = receipt_pdf(c, kind)
	frappe.response.type = "download"
	frappe.response.display_content_as = "attachment"


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=20, seconds=60)
def download_admit_card_undertaking(token: str):
	"""The candidate's own undertaking for a CLAT Admit Card not signed by the invigilator, filled with
	their name and admit card number, to sign and upload."""
	c = _candidate(token)
	from slcm.admission.clat.annexure import admit_card_undertaking_pdf

	admit = re.sub(r"[^A-Za-z0-9]+", "", c.admit_card_number or "") or "clat"
	frappe.response.filename = f"Admit-Card-Undertaking-{admit}.pdf"
	frappe.response.filecontent = admit_card_undertaking_pdf(c)
	frappe.response.type = "download"
	frappe.response.display_content_as = "attachment"


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=20, seconds=60)
def download_annexure(token: str):
	"""The candidate's own Annexure-I undertaking, filled with their name and admit card number."""
	c = _candidate(token)
	from slcm.admission.clat.annexure import annexure_pdf

	admit = re.sub(r"[^A-Za-z0-9]+", "", c.admit_card_number or "") or "clat"
	frappe.response.filename = f"Annexure-I-Undertaking-{admit}.pdf"
	frappe.response.filecontent = annexure_pdf(c)
	frappe.response.type = "download"
	frappe.response.display_content_as = "attachment"


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=6, seconds=60)
def check_fee_payment(token: str):
	"""Ask the gateway (Razorpay or Easebuzz) about the candidate's latest unpaid attempt and book it
	if it was captured (e.g. the browser closed before the confirmation came back, or the candidate is
	back from Easebuzz's payment page)."""
	c = _candidate(token)
	if c.university_fee_status != "Paid":
		from slcm.admission.clat.payment import refresh_latest

		refresh_latest(c)
	return get_portal_data(token)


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


# the Undertakings tab calls these through the portal's API path
from slcm.admission.clat.undertakings import (  # noqa: E402
	download_undertaking_template,  # noqa: F401
	submit_undertaking,  # noqa: F401
)

# Helpdesk tab (/clat-admission/helpdesk): the candidate's own Helpdesk tickets (helpdesk.py)
from slcm.admission.clat.helpdesk import (  # noqa: E402
	close_ticket,  # noqa: F401
	create_ticket,  # noqa: F401
	download_attachment,  # noqa: F401
	get_ticket,  # noqa: F401
	get_tickets,  # noqa: F401
	reply_ticket,  # noqa: F401
)

# Change requests tab: ask to change a field given by the Consortium (field_changes.py)
from slcm.admission.clat.field_changes import request_field_change  # noqa: E402, F401

# Login page and Helpdesk → Useful links: public documents (FAQs, Admission Notification …)
from slcm.admission.clat.public_documents import (  # noqa: E402
	download_public_document,  # noqa: F401
	list_public_documents,  # noqa: F401
)
