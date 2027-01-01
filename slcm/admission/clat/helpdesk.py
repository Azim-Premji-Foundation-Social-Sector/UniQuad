# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Helpdesk on the CLAT candidate portal (/clat-admission/helpdesk).

CLAT candidates are not Frappe users (they sign in with their admit card and a portal password,
see portal.py), so the Helpdesk customer portal cannot serve them. These endpoints let a signed-in
candidate raise a Helpdesk ticket (HD Ticket), read the replies and answer them. Agents work in the
Helpdesk app as usual. A ticket goes to its candidate's programme team (CLAT Programme > Helpdesk Team,
e.g. "CLAT BA LLB Team", "CLAT LLM Team"); a programme without one falls back to the ticket type
"CLAT Admission" and its "CLAT Admission Team" (set up by patch v2_0.clat_helpdesk_team). Agents are
managed on the HD Team forms.

Every endpoint is Guest, resolves the candidate only from the portal session token, and reaches only
tickets linked to that candidate's own records (the HD Ticket field `clat_candidate`; one admit card
can have a record in several rounds). Tickets are written as a system action (the Guest session has
no Helpdesk permissions). Agents' internal comments are never shown: only the mail conversation
(Communication) is.
The guest endpoints carry `# nosemgrep` (guest-whitelisted-method) after this review.
"""

import json
import os
import re

import frappe
from frappe import _
from frappe.core.utils import html2text
from frappe.rate_limiter import rate_limit
from frappe.utils import escape_html

from slcm.admission.clat import CANDIDATE, get_settings

TEAM = "CLAT Admission Team"
PROGRAMME = "CLAT Programme"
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

	for programme in frappe.get_all(PROGRAMME, pluck="name"):
		ensure_programme_team(programme)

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


# ---------------------------------------------------------------------- programme teams


def programme_team_name(programme: str) -> str:
	short = frappe.db.get_value(PROGRAMME, programme, "short_name") or programme
	return f"CLAT {short} Team"


def ensure_programme_team(programme: str) -> str | None:
	"""Give a programme its own Helpdesk team ("CLAT <short name> Team") when it has none. The new team
	starts with the agents of the CLAT Admission Team, so tickets keep being assigned after the switch;
	the office then removes who does not work on this programme (HD Team form). A team the office
	already picked is left alone. Returns the programme's team."""
	if not frappe.db.exists("DocType", "HD Team") or not frappe.get_meta(PROGRAMME).has_field(
		"helpdesk_team"
	):
		return None
	current = frappe.db.get_value(PROGRAMME, programme, "helpdesk_team")
	if current:
		return current
	name = programme_team_name(programme)
	if not frappe.db.exists("HD Team", name):
		admins = _clat_admins()
		agents = []
		if frappe.db.exists("HD Team", TEAM):
			agents = [m.user for m in frappe.get_doc("HD Team", TEAM).users if m.user not in admins]
		team = frappe.get_doc(
			{"doctype": "HD Team", "team_name": name, "users": [{"user": u} for u in agents]}
		)
		team.insert(ignore_permissions=True)  # system action: setup on migrate / a new programme
	# set directly: saving the programme would re-run its fee and level syncs
	frappe.db.set_value(PROGRAMME, programme, "helpdesk_team", name, update_modified=False)
	# CLAT Admins see every CLAT ticket: on this team too, out of its rotation
	for user in _clat_admins():
		if frappe.db.exists("HD Agent", user):
			ensure_clat_admin_agent(user)
	return name


def ticket_team(c) -> str | None:
	"""The team for a ticket of this candidate: their programme's team, if set and in use. None = the
	ticket type's team (CLAT Admission Team)."""
	programme = c.get("clat_programme")
	if not programme or not frappe.get_meta(PROGRAMME).has_field("helpdesk_team"):
		return None
	team = frappe.db.get_value(PROGRAMME, programme, "helpdesk_team")
	if team and frappe.db.get_value("HD Team", team, "disabled") == 0:
		return team
	return None


def clat_teams() -> list[str]:
	"""Every team CLAT tickets go to: the CLAT Admission Team and the programmes' teams."""
	teams = [TEAM]
	if frappe.get_meta(PROGRAMME).has_field("helpdesk_team"):
		teams += frappe.get_all(PROGRAMME, filters={"helpdesk_team": ["is", "set"]}, pluck="helpdesk_team")
	return [t for t in dict.fromkeys(teams) if frappe.db.exists("HD Team", t)]


# ---------------------------------------------------------------------- CLAT Admin as agent


def _team_rules() -> set[str]:
	return {r for r in (frappe.db.get_value("HD Team", t, "assignment_rule") for t in clat_teams()) if r}


def _in_rotation(user: str) -> bool:
	"""In a CLAT team's assignment rule (users and weighted_users are both Assignment Rule User rows)."""
	rules = _team_rules()
	return bool(rules) and bool(
		frappe.db.exists("Assignment Rule User", {"parent": ["in", list(rules)], "user": user})
	)


def _is_clat_agent(user: str) -> bool:
	"""Set up as a CLAT Admin should be: agent, member of every CLAT team, out of the auto-assignment."""
	return bool(
		frappe.db.exists("HD Agent", user)
		and all(frappe.db.exists("HD Team Member", {"parent": t, "user": user}) for t in clat_teams())
		and not _in_rotation(user)
	)


def _clat_admins() -> set[str]:
	from slcm.admission.clat.permissions import CLAT_ADMIN_ROLE

	return set(
		frappe.get_all("Has Role", filters={"role": CLAT_ADMIN_ROLE, "parenttype": "User"}, pluck="parent")
	)


def keep_clat_admins_out_of_rotation(doc, method=None):
	"""Assignment Rule validate: CLAT Admins are on every CLAT team to see and assign every CLAT
	ticket, not to be given tickets. Helpdesk copies every team member into the team's rule; take the
	CLAT Admins out again, and switch the rule off when nobody is left (Helpdesk does the same for an
	empty team: a rule without users breaks ticket saves)."""
	if doc.is_new() or doc.name not in _team_rules():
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
	"""User on_update: a user with CLAT Admin becomes a Helpdesk agent in every CLAT team, so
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
	"""Make a CLAT Admin an HD Agent and a member of every CLAT team (the CLAT Admission Team and the
	programmes' teams), kept out of their auto-assignment rotation (they see and assign tickets; agents on the team form get them). Only adds:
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
	for name in clat_teams():
		team = frappe.get_doc("HD Team", name)
		if user not in {m.user for m in team.users}:
			team.append("users", {"user": user})
			team.save(ignore_permissions=True)  # system action: the role grants the CLAT teams
			continue
		rule = team.assignment_rule
		if rule and frappe.db.exists("Assignment Rule User", {"parent": rule, "user": user}):
			# already a member before the role: re-save the rule so keep_clat_admins_out_of_rotation runs
			frappe.get_doc("Assignment Rule", rule).save(ignore_permissions=True)  # system action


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


def _category(t) -> str:
	"""status_category, with the status "Closed" as Closed: Helpdesk files that status under Resolved, but
	it refuses a customer's reply to it (HD Ticket "Closed or rated tickets cannot be updated")."""
	if t.get("status") == "Closed":
		return "Closed"
	return t.get("status_category") or ""


def _status(t) -> dict:
	"""The ticket's state in the candidate's words."""
	category = _category(t)
	if category == "Paused":
		text = _("Waiting for your reply")
	elif category in ("Resolved", "Closed"):
		text = _("Resolved") if category == "Resolved" else _("Closed")
	else:
		text = _("Open")
	return {"status": t.get("status"), "category": category, "label": text}


def _closed(t) -> bool:
	return _category(t) == "Closed" or bool(t.get("feedback"))


def _clean_text(value, field: str, limit: int) -> str:
	text = (value if isinstance(value, str) else "").strip()
	if not text:
		frappe.throw(_("Please fill in the {0}.").format(field))
	if len(text) > limit:
		frappe.throw(_("The {0} must be {1} characters or fewer.").format(field, limit))
	return text


def _as_html(text: str) -> str:
	return "<p>" + escape_html(text).replace("\n", "<br>") + "</p>"


# create_ticket's "Raised by … from the CLAT Admission portal." line, for the office: the last
# <p><em> of the candidate's first message (their own text is escaped, so it has no tags)
SOURCE_NOTE = re.compile(r"<p><em>[^<]*</em></p>\s*$")


def _without_source_note(m) -> str:
	if m.sent_or_received == "Sent":
		return m.content
	return SOURCE_NOTE.sub("", m.content or "")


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
			"agent_group",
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
				"team": r.agent_group or "",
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
			"text": html2text(_without_source_note(m) or "").strip(),
			"files": files.get(m.name, []),
		}
		for m in comms
	]
	return {
		"name": t.name,
		"subject": t.subject,
		"issue": (t.get("custom_type_of_issue") or "").removeprefix(f"{TICKET_TYPE}-"),
		"team": t.agent_group or "",
		"ticket_type": t.ticket_type or "",
		"created": t.creation,
		"updated": t.modified,
		"can_reply": not _closed(t),
		"can_close": not _closed(t),
		# Helpdesk's customer portal asks for a rating when an answered ticket is closed
		"feedback_required": not _closed(t) and _feedback_required(t),
		"feedback_options": _feedback_options() if not _closed(t) else [],
		"messages": messages,
		**_status(t),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(key="token", limit=10, seconds=60 * 60)
def create_ticket(
	token: str, issue: str, subject: str, description: str, files: list | str | None = None
) -> dict:
	"""Raise a ticket for the candidate: to their programme's team, else the CLAT Admission Team (the
	ticket type's team)."""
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
	team = ticket_team(c)
	ticket = frappe.get_doc(
		{
			"doctype": "HD Ticket",
			# set before insert, so Helpdesk does not route it by the ticket type and assigns it in this team
			**({"agent_group": team} if team else {}),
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


MAX_FEEDBACK = 1000


def _feedback_required(t) -> bool:
	"""As Helpdesk (HD Ticket.validate_feedback): a rating when the office has replied and HD Settings
	makes feedback mandatory."""
	return bool(frappe.db.get_single_value("HD Settings", "is_feedback_mandatory")) and t.has_agent_replied


def _feedback_options() -> list[dict]:
	"""Helpdesk's feedback options (HD Ticket Feedback Option); rating 0.2 = one star … 1.0 = five."""
	if not frappe.db.exists("DocType", "HD Ticket Feedback Option"):
		return []
	return frappe.get_all(
		"HD Ticket Feedback Option",
		filters={"disabled": 0},
		fields=["name", "label", "rating"],
		order_by="rating desc, label asc",
	)


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(key="token", limit=30, seconds=60 * 60)
def close_ticket(
	token: str, ticket: str, feedback: str | None = None, feedback_extra: str | None = None
) -> dict:
	"""The candidate closes their own ticket (Helpdesk's "Close" on the customer portal), with a rating
	when Helpdesk asks for one."""
	c = _candidate(token)
	_ready()
	t = _ticket(c, ticket)
	if _closed(t):
		frappe.throw(_("This ticket is already closed."))
	feedback = feedback.strip() if isinstance(feedback, str) else ""
	if feedback and feedback not in {o.name for o in _feedback_options()}:
		frappe.throw(_("Please pick one of the options."))
	if not feedback and _feedback_required(t):
		frappe.throw(_("Please rate the help you got before closing the ticket."))
	extra = feedback_extra.strip() if isinstance(feedback_extra, str) else ""
	if len(extra) > MAX_FEEDBACK:
		frappe.throw(_("The comment must be {0} characters or fewer.").format(MAX_FEEDBACK))
	if feedback:
		t.feedback = feedback  # Helpdesk sets feedback_rating from the option
		t.feedback_extra = extra or None  # Frappe escapes HTML in a Long Text on save
	t.status = "Closed"
	t.flags.closed_by_contact = True  # as Helpdesk's close_by_contact
	# system action: a portal candidate has no Frappe user; _ticket checked it is their own ticket
	t.save(ignore_permissions=True)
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


# ---------------------------------------------------------------------- office (/clat-office/helpdesk)

# the office's tabs, by what Helpdesk stores (the status Closed sits under the category Resolved: _category)
OFFICE_TABS = {
	"open": {"status_category": "Open"},
	"waiting": {"status_category": "Paused"},
	"resolved": {"status_category": "Resolved", "status": ["!=", "Closed"]},
	"closed": {"status": "Closed"},
	"all": {},
}
OFFICE_PAGE = 50
OFFICE_LABELS = {"Paused": "Waiting on candidate"}
OFFICE_FIELDS = (
	"name",
	"subject",
	"status",
	"status_category",
	"priority",
	"custom_type_of_issue",
	"agent_group",
	"raised_by",
	"custom_student_name",
	"custom_student_id",
	LINK_FIELD,
	"_assign",
	"creation",
	"modified",
)


def can_see_tickets() -> bool:
	"""Office menu: Helpdesk installed and the user may read HD Tickets (Helpdesk then shows an agent the
	tickets of their teams; a CLAT Admin is made an agent of the CLAT team, see ensure_clat_admin_agent)."""
	return bool(frappe.db.exists("DocType", "HD Ticket") and frappe.has_permission("HD Ticket", "read"))


# CLAT tickets: of the CLAT ticket type, or raised from the portal (an agent may have changed the type)
def _office_scope() -> list:
	return [["ticket_type", "=", TICKET_TYPE], [LINK_FIELD, "is", "set"]]


def _office_search(search: str) -> list[str] | None:
	"""Ticket names matching the search (ID, subject, candidate name, admit card, email); None = no search."""
	search = (search or "").strip().lstrip("#")[:100]
	if not search:
		return None
	names = []
	if search.isdigit():  # a ticket ID, or digits of an admit card / subject
		names += frappe.get_list(
			"HD Ticket", filters={"name": search}, or_filters=_office_scope(), pluck="name", limit=1
		)
	like = f"%{search}%"
	for field in ("subject", "custom_student_name", "custom_student_id", "raised_by"):
		names += frappe.get_list(
			"HD Ticket",
			filters={field: ["like", like]},
			or_filters=_office_scope(),
			pluck="name",
			limit=500,
		)
	return list(dict.fromkeys(names))


# Custom filters on the office's Helpdesk page (as Desk's Filter button): any HD Ticket field the user
# can read, these operators only. frappe.get_list applies them (parameters, permission rules).
FILTER_OPERATORS = {"=", "!=", "like", "not like", ">", "<", ">=", "<="}
FILTER_LIST_OPERATORS = {"in", "not in"}  # several ticked values of a Select or Link field
MAX_FILTER_VALUES = 100
FILTER_NO_VALUE = {
	"Section Break",
	"Column Break",
	"Tab Break",
	"HTML",
	"Button",
	"Image",
	"Fold",
	"Heading",
	"Table",
	"Table MultiSelect",
	"Password",
	"Attach",
	"Attach Image",
	"Signature",
	"Geolocation",
	"Code",
	"Text Editor",
	"HTML Editor",
	"Markdown Editor",
	"JSON",
}
MAX_CUSTOM_FILTERS = 20
STANDARD_FILTER_FIELDS = [
	{"fieldname": "name", "label": "ID", "fieldtype": "Data"},
	{"fieldname": "creation", "label": "Created On", "fieldtype": "Datetime"},
	{"fieldname": "modified", "label": "Last Updated", "fieldtype": "Datetime"},
]


def _ticket_filter_fields() -> list[dict]:
	"""HD Ticket fields the user may read and filter on (permlevel access, no layout / file fields)."""
	meta = frappe.get_meta("HD Ticket")
	levels = set(meta.get_permlevel_access("read")) | {0}
	fields = [
		{
			"fieldname": df.fieldname,
			"label": _(df.label),
			"fieldtype": df.fieldtype,
			"options": df.options or "",
		}
		for df in meta.fields
		if df.label and df.fieldtype not in FILTER_NO_VALUE and (df.permlevel or 0) in levels
	]
	return STANDARD_FILTER_FIELDS + fields


def _parse_custom_filters(filters) -> list[list]:
	"""[[field, operator, value], ...] from the page, checked against the readable fields."""
	if not filters:
		return []
	if isinstance(filters, str):
		try:
			filters = json.loads(filters)
		except ValueError:
			frappe.throw(_("Filters are not valid."))
	if not isinstance(filters, list) or len(filters) > MAX_CUSTOM_FILTERS:
		frappe.throw(_("Filters are not valid."))
	allowed = {f["fieldname"] for f in _ticket_filter_fields()}
	out = []
	for row in filters:
		if not isinstance(row, list | tuple) or len(row) != 3:
			frappe.throw(_("Filters are not valid."))
		field, op, value = row
		if field not in allowed:
			frappe.throw(_("You cannot filter on {0}.").format(field))
		if op == "is":
			if value not in ("set", "not set"):
				frappe.throw(_("Filters are not valid."))
		elif op in FILTER_LIST_OPERATORS:
			if (
				not isinstance(value, list)
				or not 0 < len(value) <= MAX_FILTER_VALUES
				or not all(isinstance(v, str) for v in value)
			):
				frappe.throw(_("Filters are not valid."))
			out.append([field, op, [v[:140] for v in value]])
			continue
		elif (
			op not in FILTER_OPERATORS or not isinstance(value, str | int | float) or isinstance(value, bool)
		):
			frappe.throw(_("Filters are not valid."))
		out.append([field, op, str(value)[:140] if isinstance(value, str) else value])
	return out


def _as_list(filters: dict) -> list[list]:
	return [[k, *v] if isinstance(v, list) else [k, "=", v] for k, v in filters.items()]


@frappe.whitelist(methods=["GET"])
def office_ticket_filter_fields() -> list[dict]:
	"""The Helpdesk page's Custom filter: the HD Ticket fields the user can filter on."""
	frappe.has_permission(CANDIDATE, "read", throw=True)  # the CLAT office, as office._check
	if not can_see_tickets():
		frappe.throw(_("You do not have access to Helpdesk tickets."), frappe.PermissionError)
	return _ticket_filter_fields()


@frappe.whitelist(methods=["GET"])
def office_tickets(
	tab: str = "open", search: str | None = None, start: int = 0, filters: str | list | None = None
) -> dict:
	"""The office's Helpdesk page: CLAT tickets the user may see (frappe.get_list: Helpdesk's own
	permission rules, e.g. agents see their teams' tickets), a page at a time, and a count per tab.
	`filters`: Custom filter rows [[field, operator, value]] (checked by _parse_custom_filters); they
	apply to the counts too. Replies are written in the Helpdesk app (`helpdesk_url`)."""
	frappe.has_permission(CANDIDATE, "read", throw=True)  # the CLAT office, as office._check
	if not can_see_tickets():
		frappe.throw(_("You do not have access to Helpdesk tickets."), frappe.PermissionError)
	if tab not in OFFICE_TABS:
		frappe.throw(_("Unknown tab."))
	start = max(0, int(start or 0))
	custom = _parse_custom_filters(filters)
	names = _office_search(search)
	base = {"name": ["in", names or [""]]} if names is not None else {}

	counts = {}
	for key, f in OFFICE_TABS.items():
		counts[key] = frappe.get_list(
			"HD Ticket",
			filters=_as_list({**base, **f}) + custom,
			or_filters=_office_scope(),
			fields=[{"COUNT": "name", "as": "n"}],
		)[0].n
	rows = frappe.get_list(
		"HD Ticket",
		filters=_as_list({**base, **OFFICE_TABS[tab]}) + custom,
		or_filters=_office_scope(),
		fields=list(OFFICE_FIELDS),
		order_by="modified desc",
		limit_start=start,
		limit=OFFICE_PAGE + 1,
	)
	more = len(rows) > OFFICE_PAGE
	rows = rows[:OFFICE_PAGE]

	assignees = {}
	for r in rows:
		r.assigned = _assigned(r._assign)
		assignees.update(dict.fromkeys(r.assigned))
	if assignees:
		assignees = dict(
			frappe.get_all(
				"User", filters={"name": ["in", list(assignees)]}, fields=["name", "full_name"], as_list=True
			)
		)
	return {
		"rows": [
			{
				"name": r.name,
				"subject": r.subject,
				"issue": (r.custom_type_of_issue or "").removeprefix(f"{TICKET_TYPE}-"),
				"team": r.agent_group or "",
				"priority": r.priority or "",
				"candidate": r.get(LINK_FIELD) or "",
				"candidate_name": r.custom_student_name or "",
				"admit_card_number": r.custom_student_id or "",
				"raised_by": r.raised_by or "",
				"assigned": [assignees.get(u) or u for u in r.assigned],
				"created": r.creation,
				"updated": r.modified,
				**_status(r),
				# the office's words (the portal says "Waiting for your reply")
				"label": OFFICE_LABELS.get(_category(r)) or _status(r)["label"],
			}
			for r in rows
		],
		"counts": counts,
		"start": start,
		"page_length": OFFICE_PAGE,
		"has_more": more,
		"helpdesk_url": "/helpdesk/tickets",
	}


# ---------------------------------------------------------------------- office: edit / delete ticked tickets


def _can_manage(ptype: str) -> bool:
	"""CLAT admins only: Helpdesk gives every agent write and delete on tickets, so the office also asks
	for delete permission on CLAT candidates, which verifiers, finance and officers do not have."""
	return bool(
		can_see_tickets()
		and frappe.has_permission(CANDIDATE, "delete")
		and frappe.has_permission("HD Ticket", ptype)
	)


def _edit_options() -> dict[str, dict]:
	"""The ticket fields the office may set in bulk: {fieldname: {label, options: {shown: stored}}}."""
	fields = {
		"status": (
			"Status",
			frappe.get_all("HD Ticket Status", {"enabled": 1}, pluck="name", order_by="name"),
		),
		"priority": (
			"Priority",
			frappe.get_all("HD Ticket Priority", {"disabled": 0}, pluck="name", order_by="integer_value"),
		),
		"agent_group": (
			"Team",
			frappe.get_all(
				"HD Team", {"name": ["in", clat_teams()], "disabled": 0}, pluck="name", order_by="name"
			),
		),
	}
	out = {f: {"label": _(label), "options": {v: v for v in values}} for f, (label, values) in fields.items()}
	if frappe.db.exists("DocType", "HD Ticket Type Of Issue"):
		issues = frappe.get_all(
			"HD Ticket Type Of Issue",
			{"ticket_type": TICKET_TYPE, "enabled": 1},
			["name", "issue_name"],
			order_by="issue_name",
		)
		out["custom_type_of_issue"] = {"label": _("Topic"), "options": {i.issue_name: i.name for i in issues}}
	return out


@frappe.whitelist(methods=["GET"])
def office_ticket_actions() -> dict:
	"""What the user may do with ticked tickets, in the shape the office's bulk bar takes."""
	frappe.has_permission(CANDIDATE, "read", throw=True)  # the CLAT office, as office._check
	can = {"bulk_edit": _can_manage("write"), "delete": _can_manage("delete")}
	fields = _edit_options() if can["bulk_edit"] else {}
	return {
		"can": can,
		"fields": [
			{
				"fieldname": name,
				"label": f["label"],
				"fieldtype": "Select",
				"options": "\n".join(["", *f["options"]]),
			}
			for name, f in fields.items()
		],
	}


def _office_ticket(name: str, ptype: str):
	"""A CLAT ticket the user may change; the office never reaches the other teams' Helpdesk tickets."""
	doc = frappe.get_doc("HD Ticket", name) if name.isdigit() else None
	if not doc or not (doc.ticket_type == TICKET_TYPE or doc.get(LINK_FIELD)):
		frappe.throw(_(TICKET_NOT_FOUND), frappe.DoesNotExistError)
	doc.check_permission(ptype)
	return doc


def _ticked(names) -> list[str]:
	from slcm.admission.clat.office import _names

	names = frappe.parse_json(names) if isinstance(names, str) else names
	# ticket IDs are numbers
	return _names([str(n) for n in names] if isinstance(names, list) else names)


@frappe.whitelist(methods=["POST"])
def office_delete_tickets(names: str | list) -> dict:
	"""Delete the ticked CLAT tickets; Helpdesk's delete permission is checked on each."""
	from slcm.admission.clat.office import _each

	if not _can_manage("delete"):
		frappe.throw(_("You do not have permission to delete tickets."), frappe.PermissionError)
	return _each(_ticked(names), lambda n: _office_ticket(n, "delete").delete())


@frappe.whitelist(methods=["POST"])
def office_update_tickets(names: str | list, fieldname: str, value: str) -> dict:
	"""Set status, priority, team or topic on the ticked CLAT tickets. Each is saved as in the Helpdesk
	app, with its rules (e.g. a ticket needs a reply before it is closed), activity log and mails."""
	from slcm.admission.clat.office import _each

	if not _can_manage("write"):
		frappe.throw(_("You do not have permission to edit tickets."), frappe.PermissionError)
	field = _edit_options().get(fieldname)
	if not field:
		frappe.throw(_("This field can't be changed in bulk."))
	if value not in field["options"]:
		frappe.throw(_("Choose a {0} from the list.").format(field["label"]))

	def apply(name):
		doc = _office_ticket(name, "write")
		doc.set(fieldname, field["options"][value])
		doc.save()

	return _each(_ticked(names), apply)


def _assigned(value) -> list[str]:
	try:
		users = frappe.parse_json(value) if value else []
	except ValueError:
		return []
	return [u for u in users if isinstance(u, str)] if isinstance(users, list) else []
