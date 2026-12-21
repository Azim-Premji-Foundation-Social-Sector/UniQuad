"""Annexure-I undertaking (as in the admission notification): a candidate whose qualifying examination
result is pending downloads it filled with their name and admit card number, signs it and uploads it.
BA LLB: Class XII ("Class XII Declaration and Signed Undertaking (Annexure-I)"); LL.M.: LL.B. ("LLB
Declaration and Signed Undertaking (Annexure-I)"). The texts follow the University's "BA LLB -
Undertaking for 12th Marksheet/ Transfer/ Migration" and "LLM - Undertaking for LLB
Certificate/Marksheet" (2026-12-21). The admit card year and the deadline come from the round."""

import frappe
from frappe.utils import escape_html, format_date
from frappe.utils.pdf import get_pdf

ROUND = "CLAT Admission Round"

ANNEXURE_HTML = """<div style="font-family:'Times New Roman',Times,serif;font-size:13pt;line-height:1.5;color:#000">
<p style="text-align:center;font-weight:bold;margin:0 0 14px">Annexure-I</p>
<p style="text-align:center;font-weight:bold;margin:0 0 30px">NATIONAL LAW SCHOOL OF INDIA UNIVERSITY, BENGALURU</p>
<p style="margin:0">To</p>
<p style="margin:8px 0 0">The Registrar</p>
<p style="margin:8px 0 0">NLSIU, Bengaluru</p>
<p style="text-align:center;margin:30px 0 30px">Sub: <u>{subject}</u></p>
<p>Sir,</p>
{paragraphs}
<p>Thanking you,</p>
<p>Yours faithfully,</p>
<p style="margin-top:40px">Signature of the candidate: ______________________</p>
<p style="margin-top:12px">{name_label}: <b>{name}</b></p>
<p style="margin-top:12px">{admit_label}: <b>{admit}</b></p>
<p style="margin-top:12px">Date: ______________________</p>
</div>"""

PDF_OPTIONS = {"margin-top": "22mm", "margin-bottom": "18mm", "margin-left": "22mm", "margin-right": "22mm"}


def annexure_pdf(candidate) -> bytes:
	from slcm.admission.clat import programme_of

	pg = candidate.programme_level == "PG"
	r = frappe.db.get_value(
		ROUND, candidate.admission_round, ["clat_year", "class_xii_deadline"], as_dict=True
	)
	r = r or frappe._dict()
	deadline = format_date(r.class_xii_deadline, "MMMM d, yyyy") if r.class_xii_deadline else ""
	deadline = escape_html(deadline or "the date notified by the University")
	clat = f"CLAT {int(r.clat_year)}" if r.clat_year else "CLAT"
	name = escape_html(candidate.candidate_name or "")
	admit = escape_html(candidate.admit_card_number or "")
	programme = programme_of(candidate)
	programme_name = (programme.programme_name if programme else "") or (
		"LL.M." if pg else "B.A., LL.B. (Hons.)"
	)
	if pg:
		subject = "UNDERTAKING FOR LL.B. (OR EQUIVALENT) MARKSHEET / CERTIFICATE / TRANSFER CERTIFICATE"
		paragraphs = [
			"This is to inform you that I have not written the LLB Examination / have not received the marksheet "
			"of my LL.B. examination, which is the qualifying examination for admission to the "
			f"{escape_html(programme_name)} Programme of your University.",
			"I undertake to withdraw myself, forfeiting fees, etc., if I fail to meet the eligibility criteria in "
			f"terms of marks and/or fail to submit the LL.B. marksheet and certificate by {deadline}.",
			"Kindly allow me to be admitted provisionally now.",
		]
		name_label, admit_label = "Name of the candidate", f"{clat} Admit Card Number"
	else:
		ug_name = (
			"5-year integrated B.A. LL. B. (Hons.)"
			if programme_name.replace(" ", "") in ("B.A.,LL.B.(Hons.)", "B.A.LL.B.(Hons.)")
			else programme_name
		)
		subject = "UNDERTAKING FOR CLASS XII MARKSHEET / CERTIFICATE / MIGRATION / TRANSFER CERTIFICATE"
		paragraphs = [
			f"This is to inform you that I <b>{name}</b>, CLAT Admit Card No. <b>{admit}</b> have not appeared for "
			"my Class XII examination/results of my Class XII examination is yet to be declared.",
			"I acknowledge that the Class XII examination is the qualifying examination for admission to the "
			f"{escape_html(ug_name)} Programme of your University.",
			"I undertake to withdraw myself, forfeiting fees, etc. if I fail to meet the eligibility criteria in "
			f"terms of marks and/or fail to submit the Class XII marksheet and certificate by {deadline}.",
			"Kindly allow me to get myself provisionally admitted now.",
		]
		name_label, admit_label = "Name of the Candidate", f"{clat} Admit Card No"
	html = ANNEXURE_HTML.format(
		subject=subject,
		paragraphs="\n".join(f'<p style="text-align:justify">{t}</p>' for t in paragraphs),
		name_label=name_label,
		name=name,
		admit_label=admit_label,
		admit=admit,
	)
	return get_pdf(html, PDF_OPTIONS)


# CLAT Admit Card not signed by the invigilator (2026-12-21, the University's "Admit Card Undertaking"):
# the candidate downloads it filled with their name, admit card number and the round's CLAT year,
# writes the exam centre, signs it and uploads it as "Undertaking: CLAT Admit Card not signed by the
# invigilator".
ADMIT_CARD_HTML = """<div style="font-family:'Times New Roman',Times,serif;font-size:13pt;line-height:1.5;color:#000">
<p style="text-align:center;font-weight:bold;margin:0 0 24px">NATIONAL LAW SCHOOL OF INDIA UNIVERSITY BENGALURU</p>
<p style="margin:0">To<br>The Registrar<br>NLSIU, Bengaluru</p>
<p style="text-align:center;margin:34px 0 24px">Sub: <u>UNDERTAKING FOR {clat} ADMIT CARD NOT SIGNED BY THE
INVIGILATOR</u></p>
<p><u>Sir,</u></p>
<p style="text-align:justify">This is to inform you that I, <b>{name}</b>, Admit Card No. <b>{admit}</b> appeared for the
{clat} Examination at ______________________ Centre.</p>
<p style="text-align:justify">I hereby submit that my {clat} Admit Card was not signed by the Invigilator during the
examination.</p>
<p style="text-align:justify">I have submitted an unsigned copy of the {clat} Admit Card to NLSIU during the counselling
and verification as part of {clat} Counselling.</p>
<p>Kindly allow me to get myself admitted now provisionally.</p>
<p>Thanking You,</p>
<p>Yours faithfully,</p>
<p style="margin:56px 0 0">______________________________</p>
<p style="margin:0">Signature of the candidate</p>
<p style="margin-top:14px">Name: <b>{name}</b></p>
<p style="margin-top:14px">Date: ______________________</p>
</div>"""


def admit_card_undertaking_pdf(candidate) -> bytes:
	year = frappe.db.get_value(ROUND, candidate.admission_round, "clat_year")
	html = ADMIT_CARD_HTML.format(
		clat=f"CLAT {int(year)}" if year else "CLAT",
		name=escape_html(candidate.candidate_name or ""),
		admit=escape_html(candidate.admit_card_number or ""),
	)
	return get_pdf(html, PDF_OPTIONS)


STAFF_FORMS = {
	# kind: (file name prefix, PDF builder)
	"annexure": ("Annexure-I-Undertaking", annexure_pdf),
	"admit_card_undertaking": ("Admit-Card-Undertaking", admit_card_undertaking_pdf),
}


@frappe.whitelist(methods=["GET"])
def download_for_candidate(candidate: str, kind: str):
	"""Staff (office app): the same filled form the candidate downloads from the portal, e.g. to send it
	to a candidate who cannot open the portal. Needs read permission on the candidate."""
	import re

	from frappe import _

	if kind not in STAFF_FORMS:
		frappe.throw(_("Unknown form."))
	if not isinstance(candidate, str) or not candidate:
		frappe.throw(_("Choose a candidate."))
	c = frappe.get_doc("CLAT Admission Candidate", candidate)
	c.check_permission("read")
	prefix, builder = STAFF_FORMS[kind]
	admit = re.sub(r"[^A-Za-z0-9]+", "", c.admit_card_number or "") or "clat"
	frappe.response.filename = f"{prefix}-{admit}.pdf"
	frappe.response.filecontent = builder(c)
	frappe.response.type = "download"
	frappe.response.display_content_as = "attachment"
