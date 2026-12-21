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
