"""Annexure-I undertaking (as in the admission notification): a candidate whose qualifying examination
result is pending downloads it filled with their name and admit card number, signs it and uploads it
as "Class XII Declaration and Signed Undertaking (Annexure-I)". UG programmes: Class XII; PG: LL.B.
The UG text follows the University's "BA LLB - Undertaking for 12th Marksheet/ Transfer/ Migration" (2026-12-21)."""

import frappe
from frappe.utils import escape_html, format_date
from frappe.utils.pdf import get_pdf

ROUND = "CLAT Admission Round"

HTML = """<div style="font-family:Arial,Helvetica,sans-serif;font-size:16pt;line-height:1.6;color:#000">
<p style="text-align:center;font-weight:bold;font-size:16pt;margin:0 0 30px">Annexure-I</p>
<p style="text-align:center;font-weight:bold;font-family:'Times New Roman',serif;font-size:16pt;margin:0 0 8px">
NATIONAL LAW SCHOOL OF INDIA UNIVERSITY BENGALURU</p>
<p style="margin:0">To<br>The Registrar<br>NLSIU, Bengaluru</p>
<p style="text-align:center;margin:22px 0 30px">Sub: <u>UNDERTAKING FOR {exam_upper} MARKSHEET AND CERTIFICATE</u></p>
<p><u>Sir,</u></p>
<p style="text-align:justify">{first}</p>
<p style="text-align:justify">I undertake to withdraw myself, forfeiting fees etc. if I fail to {attain} the eligibility criteria in
terms of marks and/or fail to submit {exam} marksheet and/or certificate by {deadline}.</p>
<p>Kindly allow me to get myself admitted now provisionally.</p>
<p>Thanking You,</p>
<p>Yours faithfully,</p>
<p style="margin-top:36px">Name of Candidate: <b>{name}</b></p>
<p style="margin-top:18px">Admit Card No.: <b>{admit}</b></p>
<p style="margin-top:18px">Signature of the candidate:</p>
<p style="margin-top:18px">Date: ______________________</p>
</div>"""


# BA LLB (Class XII appearing): the University's undertaking for the Class XII marksheet / certificate /
# migration / transfer certificate. The admit card year and the deadline come from the round.
UG_HTML = """<div style="font-family:'Times New Roman',Times,serif;font-size:13pt;line-height:1.5;color:#000">
<p style="text-align:center;font-weight:bold;margin:0 0 14px">Annexure-I</p>
<p style="text-align:center;font-weight:bold;margin:0 0 30px">NATIONAL LAW SCHOOL OF INDIA UNIVERSITY, BENGALURU</p>
<p style="margin:0">To</p>
<p style="margin:8px 0 0">The Registrar</p>
<p style="margin:8px 0 0">NLSIU, Bengaluru</p>
<p style="text-align:center;margin:30px 0 30px">Sub: <u>UNDERTAKING FOR CLASS XII MARKSHEET / CERTIFICATE / MIGRATION / TRANSFER
CERTIFICATE</u></p>
<p>Sir,</p>
<p style="text-align:justify">This is to inform you that I <b>{name}</b>, CLAT Admit Card No. <b>{admit}</b> have not appeared
for my Class XII examination/results of my Class XII examination is yet to be declared.</p>
<p style="text-align:justify">I acknowledge that the Class XII examination is the qualifying examination for admission to the
{programme} Programme of your University.</p>
<p style="text-align:justify">I undertake to withdraw myself, forfeiting fees, etc. if I fail to meet the eligibility criteria in
terms of marks and/or fail to submit the Class XII marksheet and certificate by {deadline}.</p>
<p>Kindly allow me to get myself provisionally admitted now.</p>
<p>Thanking you,</p>
<p>Yours faithfully,</p>
<p style="margin-top:40px">Signature of the candidate: ______________________</p>
<p style="margin-top:12px">Name of the Candidate: <b>{name}</b></p>
<p style="margin-top:12px">{admit_label}: <b>{admit}</b></p>
<p style="margin-top:12px">Date: ______________________</p>
</div>"""

PDF_OPTIONS = {"margin-top": "22mm", "margin-bottom": "18mm", "margin-left": "22mm", "margin-right": "22mm"}


def annexure_pdf(candidate) -> bytes:
	from slcm.admission.clat import programme_of

	pg = candidate.programme_level == "PG"
	programme = programme_of(candidate)
	name = (programme.programme_name if programme else "") or ("LL.M." if pg else "B.A., LL.B. (Hons.)")
	deadline = frappe.db.get_value(ROUND, candidate.admission_round, "class_xii_deadline")
	deadline = format_date(deadline, "MMMM d, yyyy") if deadline else "the date notified by the University"
	if not pg:
		year = frappe.db.get_value(ROUND, candidate.admission_round, "clat_year")
		programme_text = (
			"5-year integrated B.A. LL. B. (Hons.)"
			if name.replace(" ", "") in ("B.A.,LL.B.(Hons.)", "B.A.LL.B.(Hons.)")
			else name
		)
		html = UG_HTML.format(
			name=escape_html(candidate.candidate_name or ""),
			admit=escape_html(candidate.admit_card_number or ""),
			admit_label=f"CLAT {int(year)} Admit Card No" if year else "CLAT Admit Card No",
			programme=escape_html(programme_text),
			deadline=escape_html(deadline),
		)
		return get_pdf(html, PDF_OPTIONS)
	# LL.M. (LL.B. result pending)
	first = (
		"This is to inform you that I have not written the LLB Examination/have not received the marksheet "
		"and/or certificate of my LL.B. examination, which is the qualifying examination for admission to "
		f"the {name} Programme of your University."
	)
	html = HTML.format(
		exam="LL.B.",
		exam_upper="LL.B.",
		attain="attain",
		first=first,
		deadline=escape_html(deadline),
		name=escape_html(candidate.candidate_name or ""),
		admit=escape_html(candidate.admit_card_number or ""),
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
