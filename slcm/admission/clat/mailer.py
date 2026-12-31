# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Stage mails for CLAT candidates, rendered from the Email Templates chosen in CLAT Admission Settings
(and, for the mails that differ per programme, on the candidate's CLAT Programme)."""

import frappe
from frappe import _
from frappe.utils import fmt_money, format_date, format_datetime, get_datetime, get_url, now_datetime

from slcm.admission.clat import MAIL_TYPES, ROUND, get_settings, portal_url, programme_of


def _template_name(mail_type: str, candidate) -> str | None:
	spec = MAIL_TYPES[mail_type]
	if spec.get("per_programme"):
		programme = programme_of(candidate)
		return programme.get(spec["template"]) if programme else None
	return get_settings().get(spec["template"])


def _clock(dt) -> str:
	hour = dt.hour % 12 or 12
	return (
		f"{dt:%H%M} hours ({hour}{dt.strftime(':%M') if dt.minute else ''} {'am' if dt.hour < 12 else 'pm'})"
	)


def _fmt_datetime_ampm(d) -> str:
	"""1700 hours (5 pm), March 15, 2027"""
	if not d:
		return ""
	dt = get_datetime(d)
	return f"{_clock(dt)}, {format_date(dt, 'MMMM dd, yyyy')}"


def _fmt_date_time_ampm(d) -> str:
	"""March 15, 2027, 1700 hours (5 pm)"""
	if not d:
		return ""
	dt = get_datetime(d)
	return f"{format_date(dt, 'MMMM dd, yyyy')}, {_clock(dt)}"


def _public_notification_url(file_url: str | None) -> str:
	"""Absolute link to the round's Admission Notification, only when the file is public: a private
	file needs a desk login, so a candidate could not open the link."""
	if not file_url or file_url.startswith("/private/"):
		return ""
	if not file_url.startswith(("http://", "https://")) and frappe.db.get_value(
		"File", {"file_url": file_url}, "is_private"
	):
		return ""
	return get_url(file_url)


def build_context(candidate, extra: dict | None = None) -> dict:
	settings = get_settings()
	round_doc = frappe.get_cached_doc(ROUND, candidate.admission_round)
	programme = programme_of(candidate) or frappe._dict()
	ctx = {
		"doc": candidate,
		"round": round_doc,
		"settings": settings,
		"programme": programme,
		"programme_name": programme.programme_name or programme.name or "",
		"portal_link": portal_url(),
		"financial_aid_form_url": programme.financial_aid_form_url or settings.financial_aid_form_url or "",
		"fee_details_url": programme.fee_details_url or "",
		"notification_url": _public_notification_url(round_doc.notification),
		# the office's style: "January 08, 2026" and "1400 hours, January 08, 2026"
		"fmt_date": lambda d: format_date(d, "MMMM dd, yyyy") if d else "",
		"fmt_datetime": lambda d: format_datetime(d, "HHmm 'hours,' MMMM dd, yyyy") if d else "",
		"fmt_money": lambda v: fmt_money(v or 0, currency="INR"),
		# draft formats: "1300 hours on January 15, 2026", "1700 hours", "1700 hours (5 pm), March 15, 2026"
		"fmt_on": lambda d: format_datetime(d, "HHmm 'hours on' MMMM dd, yyyy") if d else "",
		"fmt_time": lambda d: format_datetime(d, "HHmm 'hours'") if d else "",
		"fmt_datetime_ampm": _fmt_datetime_ampm,
		"fmt_date_time_ampm": _fmt_date_time_ampm,
	}
	ctx.update(extra or {})
	return ctx


def render_mail(candidate, mail_type: str, extra: dict | None = None) -> tuple[str, str]:
	template = _template_name(mail_type, candidate)
	if not template:
		if MAIL_TYPES[mail_type].get("per_programme"):
			programme = programme_of(candidate)
			frappe.throw(
				_("No Email Template is set for the {0} mail of {1}. Set it on the CLAT Programme.").format(
					_(MAIL_TYPES[mail_type]["label"]), programme.name if programme else _("this programme")
				)
			)
		frappe.throw(
			_(
				"No Email Template is set for the {0} mail. Set it in CLAT Admission Settings > Mail Templates."
			).format(_(MAIL_TYPES[mail_type]["label"]))
		)
	return render_template_mail(candidate, template, extra)


def render_template_mail(candidate, template: str, extra: dict | None = None) -> tuple[str, str]:
	"""Subject and body of an Email Template for this candidate (stage mails and stage reminders)."""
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

	subject, message = render_mail(candidate, mail_type, extra)

	attachments = []
	if mail_type == "form":
		notification = frappe.db.get_value(ROUND, candidate.admission_round, "notification")
		if notification:
			attachments.append({"file_url": notification})

	if mail_type in ("fee_received", "offline_payment_accepted"):
		# Finance: the Electronic Fee Receipt of the payment goes with its mail (made here: the mail is
		# often sent from a candidate's request); a PDF that fails never stops the mail
		try:
			receipt = _e_receipt(candidate, mail_type, (extra or {}).get("offline_payment"))
			if receipt:
				attachments.append(receipt)
		except Exception:
			frappe.log_error(title="CLAT fee receipt PDF", message=frappe.get_traceback())

	_deliver(candidate, subject, message, attachments)
	candidate.db_set(MAIL_TYPES[mail_type]["stamp"], now_datetime(), update_modified=False)


def _e_receipt(candidate, mail_type: str, payment=None) -> dict | None:
	"""The Electronic Fee Receipt attachment for a payment mail: the bank transfer's own (part payment
	mail, or a fee completed by accepted transfers: the latest one), else the fee's (online payment, or
	one Finance recorded)."""
	from slcm.admission.clat import receipt

	if mail_type == "fee_received":
		if candidate.university_fee_status != "Paid":
			return None
		if not payment and receipt.paid_by_transfers(candidate):
			payment = frappe.get_doc(receipt.OFFLINE, receipt.accepted_transfers(candidate.name)[-1].name)
	if payment:
		return {
			"fname": receipt.payment_receipt_file_name(candidate, payment),
			"fcontent": receipt.payment_receipt_pdf(candidate, payment),
		}
	if mail_type == "fee_received":
		return {
			"fname": receipt.receipt_file_name(candidate, "e_receipt"),
			"fcontent": receipt.receipt_pdf(candidate, "e_receipt"),
		}
	return None


def send_template_mail(candidate, template: str, extra: dict | None = None) -> None:
	"""Queue a mail from any Email Template (the stage reminders of CLAT Admission Settings)."""
	if not candidate.email:
		frappe.throw(_("Candidate {0} has no email address.").format(candidate.name))
	subject, message = render_template_mail(candidate, template, extra)
	_deliver(candidate, subject, message)


def _deliver(candidate, subject: str, message: str, attachments: list | None = None) -> None:
	settings = get_settings()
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


def maybe_send(candidate, mail_type: str, send: bool | None = None, extra: dict | None = None) -> bool:
	"""Send when asked to, or when 'send automatically' is on and the caller did not say."""
	if send is None:
		send = bool(get_settings().auto_send_mails)
	if send:
		send_mail(candidate, mail_type, extra)
	return bool(send)


def send_portal_reset_mail(candidate, reset_link: str, first: bool = False) -> None:
	"""The candidate portal's one-hour link to set the password: the first visit (first=True) or
	'Forgot password'."""
	settings = get_settings()
	sender = None
	if settings.sender_email_account:
		sender = frappe.db.get_value("Email Account", settings.sender_email_account, "email_id")
	name = frappe.utils.escape_html(candidate.candidate_name or "")
	link = frappe.utils.escape_html(reset_link)
	short = settings.university_short_name or ""
	if first:
		subject = _("{0} CLAT Admission portal: set your password").format(short).strip()
		message = _(
			"<p>Dear {0},</p><p>To log in to the CLAT Admission portal for the first time, set your "
			'password here (the link works for one hour): <a href="{1}">{1}</a></p>'
			"<p>After that, log in with your CLAT Admit Card Number and this password.</p>"
			"<p>If you did not ask for this, ignore this mail.</p><p>Admissions Office</p>"
		).format(name, link)
	else:
		subject = _("{0} CLAT Admission portal: reset your password").format(short).strip()
		message = _(
			"<p>Dear {0},</p><p>We received a request to reset your CLAT Admission portal password. "
			'Set a new password here (the link works for one hour): <a href="{1}">{1}</a></p>'
			"<p>If you did not ask for this, ignore this mail: your password stays the same.</p>"
			"<p>Admissions Office</p>"
		).format(name, link)
	frappe.sendmail(
		recipients=[candidate.email],
		sender=sender,
		reply_to=settings.admissions_email or None,
		subject=subject,
		message=message,
		reference_doctype="CLAT Admission Candidate",
		reference_name=candidate.name,
	)
