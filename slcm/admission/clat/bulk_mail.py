# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Bulk mail from the CLAT staff app (Candidates → tick candidates → Send mail).

The office picks a CLAT Email Template (or writes a mail from scratch), may change the subject and
text for this one send, attaches files from their computer, and sends one personal mail per
candidate: the template is filled with each candidate's details, as the stage mails are
(mailer.build_context). Sending needs write permission on every candidate, as the stage actions
(bulk_action) do; a verifier still reaches only the candidates assigned to them. More than
ENQUEUE_ABOVE candidates go to a background job and the sender gets a notification.
"""

import frappe
from frappe import _
from frappe.utils import cint, escape_html, strip_html

from slcm.admission.clat import CANDIDATE

TEMPLATE_PREFIX = "CLAT - "
MAX_CANDIDATES = 1000
ENQUEUE_ABOVE = 20
MAX_ATTACHMENTS = 5
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024  # all files together: most mail servers refuse larger mails
MAX_SUBJECT = 300
MAX_BODY = 100_000


@frappe.whitelist(methods=["GET"])
def get_options() -> dict:
	"""The CLAT mail templates this user may read, and the limits the dialog shows."""
	frappe.has_permission(CANDIDATE, "write", throw=True)
	templates = []
	if frappe.has_permission("Email Template", "read"):
		templates = frappe.get_list(
			"Email Template",
			filters={"name": ["like", f"{TEMPLATE_PREFIX}%"], "enabled": 1},
			fields=["name", "subject"],
			order_by="name asc",
			limit_page_length=500,
		)
	return {
		"templates": templates,
		"max_attachments": MAX_ATTACHMENTS,
		"max_attachment_mb": MAX_ATTACHMENT_BYTES // (1024 * 1024),
		"max_candidates": MAX_CANDIDATES,
		"background_above": ENQUEUE_ABOVE,
	}


@frappe.whitelist(methods=["GET"])
def get_template(template: str) -> dict:
	"""Subject and text of one CLAT mail template, to start the mail from."""
	if not isinstance(template, str) or not template.startswith(TEMPLATE_PREFIX):
		frappe.throw(_("Choose a CLAT mail template."))
	doc = frappe.get_doc("Email Template", template)
	doc.check_permission("read")
	return {
		"name": doc.name,
		"subject": doc.subject or "",
		"body": (doc.response_html if doc.use_html else doc.response) or "",
	}


@frappe.whitelist(methods=["POST"])
def send_bulk_mail(
	names: list | str,
	subject: str,
	body: str,
	attachments: list | str | None = None,
	template: str | None = None,
) -> dict:
	"""Send the mail to each selected candidate. Returns {done, failed} or {queued, count}."""
	names = _candidate_names(names)
	subject, body = _check_text(subject, body)
	files = _attachment_ids(attachments)
	if template is not None and not isinstance(template, str):
		frappe.throw(_("Invalid template."))
	for name in names:
		frappe.has_permission(CANDIDATE, "write", doc=name, throw=True)

	kwargs = {"names": names, "subject": subject, "body": body, "files": files, "template": template or ""}
	if len(names) > ENQUEUE_ABOVE:
		frappe.enqueue(run_bulk_mail, queue="long", timeout=3600, notify_user=frappe.session.user, **kwargs)
		return {"queued": True, "count": len(names)}
	return run_bulk_mail(**kwargs)


def run_bulk_mail(names, subject, body, files, template="", notify_user=None) -> dict:
	"""One mail per candidate; a candidate that fails (no email, a template detail it lacks) is
	reported and the rest still go out."""
	from slcm.admission.clat.mailer import _deliver, build_context

	attachments = [{"fid": f} for f in files]
	done, failed = 0, []
	for name in names:
		frappe.db.savepoint("clat_bulk_mail")
		try:
			candidate = frappe.get_doc(CANDIDATE, name)
			if not candidate.email:
				frappe.throw(_("No email address."))
			ctx = build_context(candidate)
			try:
				# the office's own text in Frappe's sandboxed Jinja, as the stage mails (mailer.py)
				mail_subject = frappe.render_template(subject, ctx).strip()  # nosemgrep: frappe-ssti
				message = frappe.render_template(body, ctx)  # nosemgrep: frappe-ssti
			except Exception as e:
				frappe.throw(
					_("The mail could not be filled in for this candidate: {0}").format(str(e)[:200])
				)
			if not mail_subject:
				frappe.throw(_("The subject is empty for this candidate."))
			_deliver(candidate, mail_subject, message, attachments)
			note = _("Mail sent: {0}").format(escape_html(mail_subject))
			if template:
				note += " " + _("(from {0})").format(escape_html(template))
			if attachments:
				note += " " + _("with {0} attachment(s)").format(len(attachments))
			candidate.add_comment("Info", note)
			done += 1
		except Exception as e:
			frappe.db.rollback(save_point="clat_bulk_mail")
			frappe.clear_last_message()
			failed.append({"name": name, "error": strip_html(str(e))[:300] or _("Not sent.")})
		if notify_user and not frappe.flags.in_test:
			# a long background run keeps each mail already queued if a later candidate breaks the job
			frappe.db.commit()  # nosemgrep: frappe-manual-commit

	result = {"done": done, "failed": failed}
	if notify_user:
		_notify(notify_user, result)
	return result


def _candidate_names(names) -> list[str]:
	names = frappe.parse_json(names) if isinstance(names, str) else names
	if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
		frappe.throw(_("Select at least one candidate."))
	names = list(dict.fromkeys(names))
	if len(names) > MAX_CANDIDATES:
		frappe.throw(_("Send to at most {0} candidates at a time.").format(MAX_CANDIDATES))
	return names


def _check_text(subject, body) -> tuple[str, str]:
	from slcm.admission.clat.office import _template_problem

	subject = (subject or "").strip() if isinstance(subject, str) else ""
	body = body if isinstance(body, str) else ""
	if not subject:
		frappe.throw(_("Enter a subject."))
	if len(subject) > MAX_SUBJECT:
		frappe.throw(_("The subject must be {0} characters or fewer.").format(MAX_SUBJECT))
	if not strip_html(body).strip():
		frappe.throw(_("Write the mail text."))
	if len(body) > MAX_BODY:
		frappe.throw(_("The mail text is too long."))
	for part, text in ((_("Subject"), subject), (_("Mail text"), body)):
		problem = _template_problem(text)
		if problem:
			frappe.throw(f"{part}: {problem}")
	return subject, body


def _attachment_ids(attachments) -> list[str]:
	"""File names of the uploaded attachments: files this user may read, within the limits."""
	urls = frappe.parse_json(attachments) if isinstance(attachments, str) else (attachments or [])
	if not isinstance(urls, list) or not all(isinstance(u, str) and u for u in urls):
		frappe.throw(_("Invalid attachments."))
	urls = list(dict.fromkeys(urls))
	if len(urls) > MAX_ATTACHMENTS:
		frappe.throw(_("Attach at most {0} files.").format(MAX_ATTACHMENTS))
	ids, total = [], 0
	for url in urls:
		file_name = frappe.db.get_value("File", {"file_url": url, "is_folder": 0}, "name")
		if not file_name:
			frappe.throw(_("Attachment {0} was not found. Attach it again.").format(escape_html(url)))
		f = frappe.get_doc("File", file_name)
		f.check_permission("read")
		total += cint(f.file_size)
		ids.append(f.name)
	if total > MAX_ATTACHMENT_BYTES:
		frappe.throw(
			_("The attachments together must be smaller than {0} MB.").format(
				MAX_ATTACHMENT_BYTES // (1024 * 1024)
			)
		)
	return ids


def _notify(user, result):
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	lines = "".join(
		f"<li>{escape_html(f['name'])}: {escape_html(f['error'])}</li>" for f in result["failed"][:50]
	)
	enqueue_create_notification(
		[user],
		{
			"subject": _("CLAT mail: sent to {0}, not sent to {1}").format(
				result["done"], len(result["failed"])
			),
			"email_content": f"<ul>{lines}</ul>" if lines else "",
			"document_type": CANDIDATE,
			"type": "Alert",
		},
	)
