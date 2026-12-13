# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Undertakings on the candidate portal (Residence Life, Anti-Ragging, Medical Fitness ...).

The office keeps the forms in CLAT Undertaking and decides when candidates see them: nothing is
shown until "Show to candidates on the portal" is on (and the optional "Show from" date has come).
Candidates download the form, sign it and upload it, or agree online; each answer is a row in the
candidate's Undertakings table, which the office marks Accepted or Returned."""

import os
import re

import frappe
from frappe import _
from frappe.core.utils import html2text
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, get_datetime, now_datetime

from slcm.admission.clat import CANDIDATE, CLOSED_STATUSES, get_settings

UNDERTAKING = "CLAT Undertaking"
STAGES = {
	"Fee Paid onward": ("Fee Paid", "Admission Confirmed", "Enrolled"),
	"Provisionally Accepted onward": (
		"Provisionally Accepted",
		"Fee Pending",
		"Fee Paid",
		"Admission Confirmed",
		"Enrolled",
	),
}
UPLOAD = ("Upload signed copy", "Accept online and upload signed copy")
ACCEPT = ("Accept online", "Accept online and upload signed copy")


def visible_undertakings(candidate) -> list:
	"""The undertakings this candidate may see now, in the office's order."""
	if candidate.status in CLOSED_STATUSES:
		return []
	now = now_datetime()
	out = []
	for u in frappe.get_all(
		UNDERTAKING,
		filters={"enabled": 1, "show_on_portal": 1},
		fields=[
			"name",
			"undertaking_title",
			"visible_from",
			"programme_level",
			"show_from_stage",
			"response_type",
			"is_mandatory",
			"template_file",
			"content",
			"sort_order",
		],
		order_by="sort_order asc, undertaking_title asc",
	):
		if u.visible_from and get_datetime(u.visible_from) > now:
			continue
		if u.programme_level and u.programme_level != candidate.programme_level:
			continue
		stages = STAGES.get(u.show_from_stage)
		if stages and candidate.status not in stages:
			continue
		out.append(u)
	return out


def portal_undertakings(candidate) -> list[dict]:
	rows = {r.undertaking: r for r in candidate.get("undertakings") or []}
	out = []
	for u in visible_undertakings(candidate):
		r = rows.get(u.name)
		out.append(
			{
				"name": u.name,
				"title": u.undertaking_title,
				# the office's text as plain text (the portal shows it with its line breaks)
				"text": html2text(u.content or "").strip(),
				"has_template": bool(u.template_file),
				"upload": u.response_type in UPLOAD,
				"accept": u.response_type in ACCEPT,
				"mandatory": cint(u.is_mandatory),
				"status": r.status if r else "Pending",
				"accepted": cint(r.accepted) if r else 0,
				"file_name": os.path.basename(r.signed_file) if r and r.signed_file else None,
				"submitted_on": r.submitted_on if r else None,
				"remarks": r.remarks if r and r.status == "Returned" else None,
			}
		)
	return out


def _visible(c, undertaking: str):
	u = next((x for x in visible_undertakings(c) if x.name == undertaking), None)
	if not u:
		frappe.throw(_("This undertaking is not open for you."), frappe.PermissionError)
	return u


# candidate portal: Guest with the candidate's own session token (checked by _candidate)
@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=30, seconds=60)
def submit_undertaking(
	token: str,
	undertaking: str,
	accept: int = 0,
	filename: str | None = None,
	filedata: str | None = None,
):
	"""The candidate's answer: agree online and/or upload the signed form."""
	from slcm.admission.clat.portal import _candidate, _read_upload, save_candidate_file

	c = _candidate(token)
	u = _visible(c, undertaking)
	row = next((r for r in c.get("undertakings") or [] if r.undertaking == u.name), None)
	if row and row.status == "Accepted":
		frappe.throw(_("This undertaking has already been accepted by the Admissions Office."))
	if u.response_type in ACCEPT and not cint(accept):
		frappe.throw(_("Tick the box to agree to the undertaking."))
	file_url = None
	if u.response_type in UPLOAD:
		if not filedata:
			frappe.throw(_("Upload the signed copy of the undertaking."))
		ext, content = _read_upload(get_settings(), filename, filedata)
		admit = re.sub(r"[^A-Za-z0-9]+", "", c.admit_card_number or "")[:20] or "clat"
		label = re.sub(r"[^a-z0-9]+", "_", u.name.lower()).strip("_")[:40]
		version = 2 if row and row.signed_file else 1
		while version > 1 and frappe.db.exists(
			"File", {"attached_to_name": c.name, "file_name": f"{admit}_undertaking_{label}_v{version}.{ext}"}
		):
			version += 1
		fname = f"{admit}_undertaking_{label}{f'_v{version}' if version > 1 else ''}.{ext}"
		file_url = save_candidate_file(c, fname, content).file_url
	if not row:
		row = c.append("undertakings", {"undertaking": u.name})
	if file_url:
		if row.signed_file:
			# keep the earlier signed copy on the record (audit trail): a comment names it
			c.add_comment("Info", _("Earlier signed copy of {0}: {1}").format(u.name, row.signed_file))
		row.signed_file = file_url
	row.accepted = 1 if u.response_type in ACCEPT else 0
	row.status = "Submitted"
	row.submitted_on = now_datetime()
	row.remarks = None
	c.save_as_system()
	return {"ok": True}


# candidate portal: Guest with the candidate's own session token (checked by _candidate)
@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=30, seconds=60)
def download_undertaking_template(token: str, undertaking: str):
	"""The blank form of an undertaking the candidate can see."""
	from slcm.admission.clat.portal import _candidate

	c = _candidate(token)
	u = _visible(c, undertaking)
	if not u.template_file:
		frappe.throw(_("No form to download for this undertaking."), frappe.DoesNotExistError)
	file_name = frappe.db.get_value(
		"File",
		{"file_url": u.template_file, "attached_to_doctype": UNDERTAKING, "attached_to_name": u.name},
		"name",
	) or frappe.db.get_value("File", {"file_url": u.template_file}, "name")
	if not file_name:
		frappe.throw(
			_("The form file is missing. Please write to the Admissions Office."), frappe.DoesNotExistError
		)
	f = frappe.get_doc("File", file_name)
	# the stored File of the office's undertaking (not user input); get_full_path stays inside the site
	with open(f.get_full_path(), "rb") as fh:  # nosemgrep: frappe-security-file-traversal
		content = fh.read()
	frappe.response.filename = os.path.basename(u.template_file)
	frappe.response.filecontent = content
	frappe.response.type = "download"
	frappe.response.display_content_as = "attachment"
