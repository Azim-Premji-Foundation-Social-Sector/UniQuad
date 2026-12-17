# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Helpdesk on the CLAT candidate portal (/clat-admission/helpdesk).

CLAT candidates are not Frappe users (they sign in with their admit card and a portal password,
see portal.py), so the Helpdesk customer portal cannot serve them. These endpoints let a signed-in
candidate raise a Helpdesk ticket (HD Ticket), read the replies and answer them. Agents work in the
Helpdesk app as usual; the ticket type "CLAT Admission" routes every ticket to the
"CLAT Admission Team" (set up by patch v2_0.clat_helpdesk_team, managed on the HD Team form).

Every endpoint is Guest, resolves the candidate only from the portal session token, and reaches only
tickets linked to that candidate's own records (the HD Ticket field `clat_candidate`; one admit card
can have a record in several rounds). Tickets are written as a system action (the Guest session has
no Helpdesk permissions). Agents' internal comments are never shown: only the mail conversation
(Communication) is.
The guest endpoints carry `# nosemgrep` (guest-whitelisted-method) after this review.
"""

import os
import re

import frappe
from frappe import _
from frappe.core.utils import html2text
from frappe.rate_limiter import rate_limit
from frappe.utils import escape_html

from slcm.admission.clat import CANDIDATE, get_settings

TEAM = "CLAT Admission Team"
TICKET_TYPE = "CLAT Admission"
RAISED_BY_LABEL = "CLAT Candidate"
LINK_FIELD = "clat_candidate"
# Types of Issue the candidate picks from (HD Ticket Type Of Issue "CLAT Admission-<issue>")
ISSUES = (
	"Application Form",
	"Documents",
	"Interview",
	"Fee and Payment",
	"Reporting and Hostel",
	"Portal Login / Technical",
	"Other",
)
MAX_FILES = 3
MAX_SUBJECT = 140
MAX_TEXT = 5000
TICKET_NOT_FOUND = "This ticket was not found."


# ---------------------------------------------------------------------- setup


def setup() -> None:
	"""The team, ticket type, Types of Issue, Raised By label and the HD Ticket link field.
	Idempotent: creates only what is missing and never changes what the office set up."""
	if not frappe.db.exists("DocType", "HD Ticket"):
		return  # Helpdesk not installed on this site

	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(
		{
			"HD Ticket": [
				{
					"fieldname": LINK_FIELD,
					"label": "CLAT Candidate",
					"fieldtype": "Link",
					"options": CANDIDATE,
					"insert_after": "custom_student_id",
					"read_only": 1,
					"depends_on": f"eval:doc.{LINK_FIELD}",
					"search_index": 1,
					"description": "Raised from the CLAT Admission portal by this candidate.",
				}
			]
		},
		ignore_validate=True,
		update=False,
	)

	if not frappe.db.exists("HD Team", TEAM):
		frappe.get_doc({"doctype": "HD Team", "team_name": TEAM}).insert(ignore_permissions=True)

	if not frappe.db.exists("HD Ticket Type", TICKET_TYPE):
		frappe.get_doc(
			{
				"doctype": "HD Ticket Type",
				"name": TICKET_TYPE,
				"description": "Questions from CLAT candidates on the CLAT Admission portal.",
				"team": TEAM,
			}
		).insert(ignore_permissions=True)

	if frappe.db.exists("DocType", "HD Ticket Type Of Issue"):
		for issue in ISSUES:
			if not frappe.db.exists("HD Ticket Type Of Issue", f"{TICKET_TYPE}-{issue}"):
				frappe.get_doc(
					{
						"doctype": "HD Ticket Type Of Issue",
						"issue_name": issue,
						"ticket_type": TICKET_TYPE,
						"enabled": 1,
					}
				).insert(ignore_permissions=True)

	if frappe.db.exists("DocType", "HD Raised By Label") and not frappe.db.exists(
		"HD Raised By Label", RAISED_BY_LABEL
	):
		frappe.get_doc(
			{
				"doctype": "HD Raised By Label",
				"label_name": RAISED_BY_LABEL,
				"data_source": "Applicant",
				"enabled": 1,
			}
		).insert(ignore_permissions=True)


# ---------------------------------------------------------------------- CLAT Admin as agent


def _team_rule() -> str | None:
	return (
		frappe.db.get_value("HD Team", TEAM, "assignment_rule") if frappe.db.exists("HD Team", TEAM) else None
	)


def _in_rotation(user: str) -> bool:
	"""In the CLAT team's assignment rule (users and weighted_users are both Assignment Rule User rows)."""
	rule = _team_rule()
	return bool(rule) and bool(frappe.db.exists("Assignment Rule User", {"parent": rule, "user": user}))


def _is_clat_agent(user: str) -> bool:
	"""Set up as a CLAT Admin should be: agent, team member, out of the auto-assignment rotation."""
	return bool(
		frappe.db.exists("HD Agent", user)
		and frappe.db.exists("HD Team Member", {"parent": TEAM, "user": user})
		and not _in_rotation(user)
	)


def _clat_admins() -> set[str]:
	from slcm.admission.clat.permissions import CLAT_ADMIN_ROLE

	return set(
		frappe.get_all("Has Role", filters={"role": CLAT_ADMIN_ROLE, "parenttype": "User"}, pluck="parent")
	)


def keep_clat_admins_out_of_rotation(doc, method=None):
	"""Assignment Rule validate: CLAT Admins are on the CLAT Admission Team to see and assign every CLAT
	ticket, not to be given tickets. Helpdesk copies every team member into the team's rule; take the
	CLAT Admins out again, and switch the rule off when nobody is left (Helpdesk does the same for an
	empty team: a rule without users breaks ticket saves)."""
	if doc.is_new() or doc.name != _team_rule():
		return
	admins = _clat_admins()
	if not admins:
		return
	for table in ("users", "weighted_users"):
		if doc.meta.has_field(table):
			doc.set(table, [r for r in doc.get(table) or [] if r.user not in admins])
	left = [r.user for t in ("users", "weighted_users") if doc.meta.has_field(t) for r in doc.get(t) or []]
	if not left:
		doc.disabled = 1


def queue_clat_admin_agent(doc, method=None):
	"""User on_update: a user with CLAT Admin becomes a Helpdesk agent in the CLAT Admission Team, so
	they see and can assign every CLAT ticket (Helpdesk shows tickets to agents only, by team). Runs after the commit
	as a job: making an agent saves the User again (Agent role), which must not happen inside this save."""
	from slcm.admission.clat.permissions import CLAT_ADMIN_ROLE

	# a test run commits users mid-run: no Helpdesk agents from a background job (tests call ensure_* directly)
	if frappe.in_test or not doc.enabled or not frappe.db.exists("DocType", "HD Agent"):
		return
	if CLAT_ADMIN_ROLE not in {r.role for r in doc.get("roles") or []} or _is_clat_agent(doc.name):
		return
	frappe.enqueue(
		"slcm.admission.clat.helpdesk.ensure_clat_admin_agent",
		user=doc.name,
		enqueue_after_commit=True,
		job_id=f"clat_admin_agent::{doc.name}",
		deduplicate=True,
	)


def ensure_clat_admin_agent(user: str) -> None:
	"""Make a CLAT Admin an HD Agent and a member of the CLAT Admission Team, kept out of its
	auto-assignment rotation (they see and assign tickets; agents on the team form get them). Only adds:
	an existing agent and other team memberships are left as they are, and removing the role removes
	nothing."""
	from slcm.admission.clat.permissions import CLAT_ADMIN_ROLE

	if not frappe.db.exists("DocType", "HD Agent") or not frappe.db.exists("User", user):
		return
	if CLAT_ADMIN_ROLE not in frappe.get_roles(user):
		return
	if not frappe.db.exists("HD Team", TEAM):
		setup()
	if not frappe.db.exists("HD Agent", user):
		frappe.get_doc(
			{
				"doctype": "HD Agent",
				"user": user,
				"agent_name": frappe.db.get_value("User", user, "full_name") or user,
				"is_active": 1,
			}
		).insert(ignore_permissions=True)  # system action: the role grants Helpdesk access
	team = frappe.get_doc("HD Team", TEAM)
	if user not in {m.user for m in team.users}:
		team.append("users", {"user": user})
		team.save(ignore_permissions=True)  # system action: the role grants the CLAT team
	elif _in_rotation(user):
		# already a member before the role: re-save the rule so keep_clat_admins_out_of_rotation runs
		frappe.get_doc("Assignment Rule", _team_rule()).save(ignore_permissions=True)  # system action


# ---------------------------------------------------------------------- helpers


def _candidate(token):
	from slcm.admission.clat.portal import _candidate as portal_candidate

	return portal_candidate(token)


def _ready():
	if not (
		frappe.db.exists("DocType", "HD Ticket")
		and frappe.db.exists("HD Ticket Type", TICKET_TYPE)
		and frappe.get_meta("HD Ticket").has_field(LINK_FIELD)
	):
		frappe.throw(_("The helpdesk is not available yet. Please write to the Admissions Office."))


def _own_records(c) -> list[str]:
	"""Every record of this candidate's admit card (a ticket raised in an earlier round stays visible)."""
	if not c.admit_card_number:
		return [c.name]
	return frappe.get_all(CANDIDATE, filters={"admit_card_number": c.admit_card_number}, pluck="name") or [
		c.name
	]


def _ticket(c, ticket):
	"""One of the candidate's own tickets; anything else is "not found" (never says whose it is)."""
	if not isinstance(ticket, str | int) or not str(ticket).isdigit():
		frappe.throw(_(TICKET_NOT_FOUND), frappe.DoesNotExistError)
	owner = frappe.db.get_value("HD Ticket", str(ticket), LINK_FIELD)
	if not owner or owner not in _own_records(c):
		frappe.throw(_(TICKET_NOT_FOUND), frappe.DoesNotExistError)
	return frappe.get_doc("HD Ticket", str(ticket))


def _status(t) -> dict:
	"""The ticket's state in the candidate's words."""
	category = t.get("status_category") or ""
	if category == "Paused":
		text = _("Waiting for your reply")
	elif category in ("Resolved", "Closed"):
		text = _("Resolved") if category == "Resolved" else _("Closed")
	else:
		text = _("Open")
	return {"status": t.get("status"), "category": category, "label": text}


def _closed(t) -> bool:
	return (t.get("status_category") == "Closed") or bool(t.get("feedback"))


def _clean_text(value, field: str, limit: int) -> str:
	text = (value if isinstance(value, str) else "").strip()
	if not text:
		frappe.throw(_("Please fill in the {0}.").format(field))
	if len(text) > limit:
		frappe.throw(_("The {0} must be {1} characters or fewer.").format(field, limit))
	return text


def _as_html(text: str) -> str:
	return "<p>" + escape_html(text).replace("\n", "<br>") + "</p>"


def _save_files(c, files) -> list[str]:
	"""Check the uploads (types, size and content as the portal's documents) and save them as
	private files; Helpdesk attaches them to the message. Returns the File names."""
	from pypdf.errors import PdfReadError

	from slcm.admission.clat.portal import _read_upload

	files = frappe.parse_json(files) if isinstance(files, str) else (files or [])
	if not isinstance(files, list) or not all(isinstance(f, dict) for f in files):
		frappe.throw(_("Invalid attachments."))
	if len(files) > MAX_FILES:
		frappe.throw(_("You can attach up to {0} files.").format(MAX_FILES))
	settings = get_settings()
	checked = [
		(f.get("filename"), *_read_upload(settings, f.get("filename"), f.get("filedata"))) for f in files
	]
	admit = re.sub(r"[^A-Za-z0-9]+", "", c.admit_card_number or "")[:20] or "clat"
	names = []
	for i, (filename, ext, content) in enumerate(checked, start=1):
		stem = re.sub(r"[^A-Za-z0-9]+", "_", os.path.splitext(os.path.basename(filename or ""))[0]).strip(
			"_"
		)[:40]
		doc = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{admit}_helpdesk_{stem or i}.{ext}",
				"content": content,
				"is_private": 1,
			}
		)
		try:
			doc.insert(ignore_permissions=True)  # system action: the Guest portal saves its own upload
		except PdfReadError:
			frappe.throw(_("{0} could not be read. Please upload a valid PDF.").format(escape_html(filename)))
		names.append(doc.name)
	return names


def _mark_sender(ticket_name: str, c) -> None:
	"""Helpdesk writes the session user (Guest) as the sender of the candidate's message; agents
	need the candidate's email and name."""
	frappe.db.set_value(
		"Communication",
		{"reference_doctype": "HD Ticket", "reference_name": ticket_name, "sender": "Guest"},
		{"sender": c.email, "sender_full_name": c.candidate_name},
		update_modified=False,
	)


# ---------------------------------------------------------------------- endpoints


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=60, seconds=60)
def get_tickets(token: str) -> dict:
	"""The candidate's tickets, newest first, and the issue types for a new one."""
	c = _candidate(token)
	_ready()
	rows = frappe.get_all(
		"HD Ticket",
		filters={LINK_FIELD: ["in", _own_records(c)]},
		fields=[
			"name",
			"subject",
			"status",
			"status_category",
			"feedback",
			"creation",
			"modified",
			"custom_type_of_issue",
		],
		order_by="modified desc",
		limit_page_length=100,
	)
	return {
		"tickets": [
			{
				"name": r.name,
				"subject": r.subject,
				"issue": (r.custom_type_of_issue or "").removeprefix(f"{TICKET_TYPE}-"),
				"created": r.creation,
				"updated": r.modified,
				**_status(r),
			}
			for r in rows
		],
		"issues": [i for i in ISSUES if _issue_enabled(i)],
		"has_email": bool(c.email),
		"max_files": MAX_FILES,
	}


def _issue_enabled(issue: str) -> bool:
	if not frappe.db.exists("DocType", "HD Ticket Type Of Issue"):
		return False
	return bool(frappe.db.get_value("HD Ticket Type Of Issue", f"{TICKET_TYPE}-{issue}", "enabled"))


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=60, seconds=60)
def get_ticket(token: str, ticket: str) -> dict:
	"""One ticket with its conversation (mails only, oldest first) and the files on each message."""
	c = _candidate(token)
	_ready()
	t = _ticket(c, ticket)
	comms = frappe.get_all(
		"Communication",
		filters={
			"reference_doctype": "HD Ticket",
			"reference_name": t.name,
			"communication_type": "Communication",
		},
		fields=["name", "sent_or_received", "content", "creation", "sender_full_name"],
		order_by="creation asc",
		limit_page_length=500,
	)
	files = {}
	if comms:
		for f in frappe.get_all(
			"File",
			filters={
				"attached_to_doctype": "Communication",
				"attached_to_name": ["in", [m.name for m in comms]],
			},
			fields=["name", "file_name", "attached_to_name"],
		):
			files.setdefault(f.attached_to_name, []).append({"id": f.name, "name": f.file_name})
	messages = [
		{
			"id": m.name,
			"from_office": m.sent_or_received == "Sent",
			"author": _("Admissions Office") if m.sent_or_received == "Sent" else _("You"),
			"at": m.creation,
			# plain text: the portal never renders mail HTML
			"text": html2text(m.content or "").strip(),
			"files": files.get(m.name, []),
		}
		for m in comms
	]
	return {
		"name": t.name,
		"subject": t.subject,
		"issue": (t.get("custom_type_of_issue") or "").removeprefix(f"{TICKET_TYPE}-"),
		"created": t.creation,
		"can_reply": not _closed(t),
		"messages": messages,
		**_status(t),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(key="token", limit=10, seconds=60 * 60)
def create_ticket(
	token: str, issue: str, subject: str, description: str, files: list | str | None = None
) -> dict:
	"""Raise a ticket for the candidate (routed to the CLAT Admission Team by its ticket type)."""
	c = _candidate(token)
	_ready()
	if not c.email:
		frappe.throw(_("Your record has no email address. Please write to the Admissions Office."))
	if not isinstance(issue, str) or issue not in ISSUES or not _issue_enabled(issue):
		frappe.throw(_("Please choose what your question is about."))
	subject = _clean_text(subject, _("subject"), MAX_SUBJECT)
	description = _clean_text(description, _("description"), MAX_TEXT)
	file_names = _save_files(c, files)

	source = _("Raised by {0} (CLAT admit card {1}, {2}) from the CLAT Admission portal.").format(
		escape_html(c.candidate_name or ""), escape_html(c.admit_card_number or ""), escape_html(c.name)
	)
	ticket = frappe.get_doc(
		{
			"doctype": "HD Ticket",
			"subject": subject,
			"description": f"{_as_html(description)}<p><em>{source}</em></p>",
			"raised_by": c.email,
			"ticket_type": TICKET_TYPE,
			"custom_type_of_issue": f"{TICKET_TYPE}-{issue}",
			"via_customer_portal": 1,
			"custom_student_name": c.candidate_name,
			"custom_student_id": c.admit_card_number,
			"custom_contact_number": c.mobile or None,
			LINK_FIELD: c.name,
			# Helpdesk moves these onto the ticket's first message
			"attachments": [{"name": n} for n in file_names],
		}
	)
	# system action: a portal candidate has no Frappe user, so no Helpdesk permissions
	ticket.insert(ignore_permissions=True)
	_mark_sender(ticket.name, c)
	if frappe.db.exists("HD Raised By Label", RAISED_BY_LABEL):
		ticket.db_set("custom_raised_by_label", RAISED_BY_LABEL, update_modified=False)
	return {"ticket": ticket.name}


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(key="token", limit=30, seconds=60 * 60)
def reply_ticket(token: str, ticket: str, message: str, files: list | str | None = None) -> dict:
	"""The candidate's answer on their own ticket; a resolved ticket opens again."""
	c = _candidate(token)
	_ready()
	t = _ticket(c, ticket)
	if _closed(t):
		frappe.throw(_("This ticket is closed. Please raise a new ticket."))
	if not c.email:
		frappe.throw(_("Your record has no email address. Please write to the Admissions Office."))
	message = _clean_text(message, _("message"), MAX_TEXT)
	file_names = _save_files(c, files)
	# Helpdesk's own "reply from the customer" (reopens the ticket, mails the assigned agents)
	t.create_communication_via_contact(_as_html(message), attachments=[{"name": n} for n in file_names])
	_mark_sender(t.name, c)
	return {"ticket": t.name}


VIEW_TYPES = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=60, seconds=60)
def download_attachment(token: str, ticket: str, file: str):
	"""A file on a message of the candidate's own ticket (private files: served after the token check)."""
	c = _candidate(token)
	_ready()
	t = _ticket(c, ticket)
	f = frappe.db.get_value(
		"File",
		file if isinstance(file, str) else "",
		["name", "file_url", "file_name", "attached_to_doctype", "attached_to_name"],
		as_dict=True,
	)
	ref = (
		frappe.db.get_value(
			"Communication", f.attached_to_name, ["reference_doctype", "reference_name"], as_dict=True
		)
		if f and f.attached_to_doctype == "Communication"
		else None
	)
	if not ref or ref.reference_doctype != "HD Ticket" or ref.reference_name != t.name:
		frappe.throw(_("This file was not found."), frappe.DoesNotExistError)
	if not (f.file_url or "").startswith(("/files/", "/private/files/")):
		frappe.throw(_("This file was not found."), frappe.DoesNotExistError)
	ext = (os.path.splitext(f.file_name or f.file_url)[1] or "").lower().lstrip(".")
	# raw bytes of a stored File on this ticket's message (not user input); get_full_path() keeps it
	# inside the site's files
	path = frappe.get_doc("File", f.name).get_full_path()
	with open(path, "rb") as fh:  # nosemgrep: frappe-security-file-traversal
		content = fh.read()
	frappe.response.filename = f.file_name or os.path.basename(f.file_url)
	frappe.response.filecontent = content
	# only PDF and images open in the browser; anything else (e.g. an agent's Word file) downloads
	frappe.response.content_type = VIEW_TYPES.get(ext, "application/octet-stream")
	frappe.response.display_content_as = "inline" if ext in VIEW_TYPES else "attachment"
	frappe.response.type = "download"
