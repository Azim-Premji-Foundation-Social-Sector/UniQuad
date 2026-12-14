"""Annexure-I undertaking (as in the admission notification): a candidate whose qualifying examination
result is pending downloads it filled with their name and admit card number, signs it and uploads it
as "Class XII Declaration and Signed Undertaking (Annexure-I)". UG programmes: Class XII; PG: LL.B."""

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


def annexure_pdf(candidate) -> bytes:
	from slcm.admission.clat import programme_of

	pg = candidate.programme_level == "PG"
	programme = programme_of(candidate)
	name = (programme.programme_name if programme else "") or ("LL.M." if pg else "B.A., LL.B. (Hons.)")
	deadline = frappe.db.get_value(ROUND, candidate.admission_round, "class_xii_deadline")
	deadline = format_date(deadline, "MMMM d, yyyy") if deadline else "the date notified by the University"
	if pg:
		exam, exam_upper, attain = "LL.B.", "LL.B.", "attain"
		first = (
			"This is to inform you that I have not written the LLB Examination/have not received the marksheet "
			"and/or certificate of my LL.B. examination, which is the qualifying examination for admission to "
			f"the {name} Programme of your University."
		)
	else:
		exam, exam_upper, attain = "Class XII", "CLASS XII", "meet"
		first = (
			"This is to inform you that I have not appeared for my Class XII examination/results of my Class XII "
			"examination is yet to be declared. I acknowledge that the Class XII examination is the qualifying "
			f"examination for admission to the {name} Programme of your University."
		)
	html = HTML.format(
		exam=exam,
		exam_upper=exam_upper,
		attain=attain,
		first=first,
		deadline=escape_html(deadline),
		name=escape_html(candidate.candidate_name or ""),
		admit=escape_html(candidate.admit_card_number or ""),
	)
	return get_pdf(
		html, {"margin-top": "22mm", "margin-bottom": "18mm", "margin-left": "22mm", "margin-right": "22mm"}
	)
