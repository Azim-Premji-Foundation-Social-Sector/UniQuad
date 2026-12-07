# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Stage mails for CLAT candidates, rendered from the Email Templates chosen in CLAT Admission Settings."""

import frappe
from frappe import _
from frappe.utils import fmt_money, format_date, format_datetime, now_datetime

from slcm.admission.clat import MAIL_TYPES, ROUND, get_settings, portal_url


def _template_name(mail_type: str, programme_level: str) -> str | None:
	spec = MAIL_TYPES[mail_type]["template"]
	field = spec if isinstance(spec, str) else (spec[1] if programme_level == "PG" else spec[0])
	return get_settings().get(field)


def build_context(candidate, extra: dict | None = None) -> dict:
	settings = get_settings()
	round_doc = frappe.get_cached_doc(ROUND, candidate.admission_round)
	programme_name = "LL.M." if candidate.programme_level == "PG" else "B.A., LL.B. (Hons.)"
	ctx = {
		"doc": candidate,
		"round": round_doc,
		"settings": settings,
		"programme_name": programme_name,
		"portal_link": portal_url(candidate.portal_token) if candidate.portal_token else "",
		"fee_details_url": settings.fee_details_url_pg
		if candidate.programme_level == "PG"
		else settings.fee_details_url_ug,
		# the office's style: "January 08, 2026" and "1400 hours, January 08, 2026"
		"fmt_date": lambda d: format_date(d, "MMMM dd, yyyy") if d else "",
		"fmt_datetime": lambda d: format_datetime(d, "HHmm 'hours,' MMMM dd, yyyy") if d else "",
		"fmt_money": lambda v: fmt_money(v or 0, currency="INR"),
	}
	ctx.update(extra or {})
	return ctx


def render_mail(candidate, mail_type: str, extra: dict | None = None) -> tuple[str, str]:
	template = _template_name(mail_type, candidate.programme_level)
	if not template:
		frappe.throw(
			_(
				"No Email Template is set for the {0} mail. Set it in CLAT Admission Settings > Mail Templates."
			).format(_(MAIL_TYPES[mail_type]["label"]))
		)
	tpl = frappe.get_cached_doc("Email Template", template)
	ctx = build_context(candidate, extra)
	# Email Templates are written by the admissions office (System Manager / Admission Admin), rendered in
	# Frappe's sandboxed Jinja exactly as Frappe's own Email Template feature does
	subject = frappe.render_template(tpl.subject or "", ctx)  # nosemgrep: frappe-ssti
	source = (tpl.response_html if tpl.use_html else tpl.response) or ""
	body = frappe.render_template(source, ctx)  # nosemgrep: frappe-ssti
	return subject, body


def send_mail(candidate, mail_type: str, extra: dict | None = None) -> None:
	"""Queue one stage mail to the candidate and stamp the candidate's mail field."""
	if mail_type not in MAIL_TYPES:
		frappe.throw(_("Unknown mail type {0}").format(mail_type))
	if not candidate.email:
		frappe.throw(_("Candidate {0} has no email address.").format(candidate.name))

	settings = get_settings()
	subject, message = render_mail(candidate, mail_type, extra)

	attachments = []
	if mail_type == "form":
		notification = frappe.db.get_value(ROUND, candidate.admission_round, "notification")
		if notification:
			attachments.append({"file_url": notification})

	sender = None
	if settings.sender_email_account:
		sender = frappe.db.get_value("Email Account", settings.sender_email_account, "email_id")

	frappe.sendmail(
		recipients=[candidate.email],
		cc=[settings.admissions_email]
		if settings.cc_admissions_on_mails and settings.admissions_email
		else None,
		sender=sender,
		reply_to=settings.admissions_email or None,
		subject=subject,
		message=message,
		attachments=attachments or None,
		reference_doctype=candidate.doctype,
		reference_name=candidate.name,
	)
	candidate.db_set(MAIL_TYPES[mail_type]["stamp"], now_datetime(), update_modified=False)


def maybe_send(candidate, mail_type: str, send: bool | None = None, extra: dict | None = None) -> bool:
	"""Send when asked to, or when 'send automatically' is on and the caller did not say."""
	if send is None:
		send = bool(get_settings().auto_send_mails)
	if send:
		send_mail(candidate, mail_type, extra)
	return bool(send)
