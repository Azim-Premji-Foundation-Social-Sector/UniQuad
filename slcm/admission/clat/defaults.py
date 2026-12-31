# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Default CLAT settings: mail templates (from the Admissions Office's drafts), the document checklist
and the verifier pointers. Applied by a patch; only fills what is empty, so office edits are kept."""

import frappe

AUTHORITIES = (
	"Issued only by: District Magistrate, Additional Magistrate, Collector, Deputy Commissioner, Additional Deputy "
	"Commissioner, Deputy Collector, First Class Stipendiary Magistrate, Sub-Divisional Magistrate, Taluka Magistrate, "
	"Executive Magistrate, Extra Assistant Commissioner (not below First Class Stipendiary Magistrate), Chief Presidency / "
	"Additional Chief Presidency / Presidency Magistrate, Revenue Officer not below Tehsildar, or the Sub-Divisional "
	"Officer of the area where the candidate or family lives."
)

DOCUMENT_REQUIREMENTS = [
	("CLAT Admit Card (signed by the invigilator)", "Both", "Always", 1, ""),
	(
		"Undertaking: CLAT Admit Card not signed by the invigilator",
		"Both",
		"Always",
		0,
		"Only if your CLAT Admit Card is not signed by the invigilator: the undertaking, signed by you.",
	),
	("Passport-size colour photograph", "Both", "Always", 1, "Recent, front-facing."),
	("Class X Marksheet", "UG", "Always", 1, "DigiLocker copy accepted for counselling."),
	# LL.M. (2026-12-22): the DigiLocker note is for BA LLB, so no guidance
	("Class X Marksheet", "PG", "Always", 1, ""),
	(
		"Birth Certificate",
		"Both",
		"DOB not on Class X Marksheet",
		1,
		"Only if your date of birth is not mentioned on your Class X marks card.",
	),
	(
		"Class XII Marksheet",
		"UG",
		"Class XII Passed",
		1,
		"Candidates who took Class XII in the previous year or earlier must upload the marksheet. DigiLocker copy accepted.",
	),
	# LL.M. (2026-12-21): the BA LLB note on the Class XII marksheet does not apply, so no guidance
	("Class XII Marksheet", "PG", "Class XII Passed", 1, ""),
	(
		"Class XII Declaration and Signed Undertaking (Annexure-I)",
		"UG",
		"Class XII Appearing",
		1,
		"Only if Class XII is Appearing: the Annexure-I declaration with your signed undertaking, as one file. Admission "
		"stays provisional until the marksheet is submitted by the Class XII deadline.",
	),
	(
		"LLB Degree Certificate",
		"PG",
		"LLB Degree Certificate",
		1,
		"Your law undergraduate degree certificate (LL.B. 3-year or integrated 5-year LL.B.).",
	),
	(
		"LLB Provisional Degree Certificate",
		"PG",
		"LLB Provisional Degree Certificate",
		1,
		"Only if the degree certificate is not issued yet: the provisional degree certificate from your university. "
		"The degree certificate is verified on the Reporting Day.",
	),
	(
		"LLB Transcript / Consolidated Marksheets",
		"PG",
		"LLB Completed",
		1,
		"Transcript or the marksheets of every year / semester of your law degree, as one file.",
	),
	(
		"LLB Declaration and Signed Undertaking (Annexure-I)",
		"PG",
		"LLB Awaiting Result",
		1,
		"Only if your LL.B. result is awaited: the Annexure-I declaration with your signed undertaking, as one "
		"file. Admission stays provisional until the LL.B. marksheet and certificate are submitted by the "
		"marksheet deadline.",
	),
	(
		"Caste Certificate (SC / ST / OBC-NCL)",
		"Both",
		"Allotted SC/ST/OBC",
		1,
		"Required when the allotted seat is SC, ST or OBC (not your own category). "
		+ AUTHORITIES
		+ " OBC certificate must state Non-Creamy Layer and be valid; where no validity is stated, "
		"it must not be older than one year as on the reference date.",
	),
	(
		"EWS Certificate",
		"Both",
		"Allotted EWS",
		1,
		"Required when the allotted seat is EWS. "
		+ AUTHORITIES
		+ " Must not be older than one year as on the reference date.",
	),
	(
		"Disability Certificate / UDID Card",
		"Both",
		"Horizontal: PwD",
		1,
		"Must state benchmark disability of 40% or more. Issued by a Medical Board, CMO, Medical Superintendent, Civil "
		"Surgeon or Director of a government hospital, or another authority designated by the State/UT.",
	),
	(
		"Karnataka Study Certificate",
		"Both",
		"Horizontal: Karnataka Student",
		1,
		"Required for a Karnataka Student seat (e.g. GC-KA, OBC-KA, SC-KA, ST-KA, EWS-KA, KA-Students). Study "
		"certificate(s) from duly recognised and affiliated schools/colleges showing at least seven years of study "
		"in Karnataka. Combine all your study certificates into one PDF and upload that one file. A domicile "
		"certificate is not accepted.",
	),
	(
		"Government Photo ID",
		"Both",
		"Always",
		1,
		"Driving Licence, Aadhaar, Passport, Voter ID, Ration Card or PAN card (with photo).",
	),
	("Any other relevant document", "Both", "Always", 0, "Optional."),
]

VERIFIER_CHECKLIST = """
<p><b>Interview pointers</b></p>
<ul>
<li>The candidate shows the original of every document; match each against the upload.</li>
<li>Ask one or two questions on the uploaded data if anything is unclear.</li>
<li>If originals are with a parent / guardian living separately, the parent / guardian joins the call.</li>
</ul>
<p><b>Things to watch out for</b></p>
<ul>
<li>Name and details are consistent across all documents.</li>
<li>SC/ST certificates have no expiry and can be accepted.</li>
<li>OBC certificate must mention Non-Creamy Layer. If a validity is stated, it must be within it; if none, not older than one year. If the OBC certificate has no validity, escalate to the Faculty Coordinator.</li>
<li>EWS certificate cannot be older than one year.</li>
<li>PwD certificate must state 40% benchmark disability; if it states temporary validity, check it has not expired.</li>
<li>Karnataka category: check school / college names; domicile certificate is not accepted.</li>
<li>Photo ID must carry a photo: PAN without photo is not accepted.</li>
<li>Class XII 45% / 40% and LLB 50% / 45% minimum marks as notified. Any doubt: escalate to the Faculty Coordinator.</li>
</ul>
"""

SIGN = "<p>Sincerely,<br>{{ (settings.signature or 'Admissions Office').replace('\\n', '<br>') }}</p>"


def button(label: str, url: str = "{{ portal_link }}") -> str:
	"""Email-safe call-to-action button in NLS maroon (table-based so Outlook and Gmail render it),
	with a small copy-the-link line for mail apps that block buttons."""
	return (
		'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:18px 0 6px">'
		'<tr><td align="center" bgcolor="#920C24" style="border-radius:6px;background:#920C24">'
		'<a href="' + url + '" target="_blank" style="display:inline-block;padding:12px 26px;'
		"font-family:Arial,Helvetica,sans-serif;font-size:15px;font-weight:bold;color:#ffffff;"
		'text-decoration:none;border-radius:6px">' + label + "</a></td></tr></table>"
		'<p style="font-size:12px;color:#6b6b6b;margin:4px 0 14px">If the button does not open, copy this link '
		'into your browser: <a href="' + url + '" style="color:#920C24">' + url + "</a></p>"
	)


# Original link markup -> button markup. Used for the defaults below and, by a patch, to upgrade
# templates already saved on a site (only where the original text is still there).
LINK_UPGRADES = [
	(
		'using your personal link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>',
		"using the button below.</p>" + button("Fill the Admission Form"),
	),
	(
		'through this payment link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>',
		"using the button below.</p>" + button("Pay the University Fee"),
	),
	(
		'Meeting link: {% if doc.meeting_link %}<a href="{{ doc.meeting_link }}">Join the meeting</a>'
		"{% else %}will be shared separately{% endif %}<br>",
		"Meeting link: {% if doc.meeting_link %}use the button below{% else %}will be shared separately{% endif %}<br>",
	),
	(
		"Time Slot: <b>{{ doc.interview_time }}</b></p>",
		"Time Slot: <b>{{ doc.interview_time }}</b></p>"
		"{% if doc.meeting_link %}"
		+ button("Join the Teams Meeting", "{{ doc.meeting_link }}")
		+ "{% endif %}",
	),
	(
		'using your link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>',
		"using the button below.</p>" + button("Open Your Admission Form"),
	),
	(
		'using your link at the earliest: <a href="{{ portal_link }}">{{ portal_link }}</a>. Your provisional '
		"admission can be accepted only after the documents are in order.</p>",
		"at the earliest using the button below. Your provisional admission can be accepted only after the "
		"documents are in order.</p>" + button("Upload Documents"),
	),
	(
		'<p>Pay through your link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>',
		button("Pay the University Fee"),
	),
	(
		'<p>Upload it through your link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>',
		button("Upload Class XII Marksheet"),
	),
]


# Since 2026-12-07 the portal needs a login (admit card + password), so every portal button tells
# the candidate how to log in. Email-safe markup (tables, inline styles).
LOGIN_BOX = (
	'<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" '
	'style="margin:4px 0 18px;border:1px solid #e8c3ca;background:#fbf1f3;border-radius:6px">'
	'<tr><td style="padding:12px 16px;font-family:Arial,Helvetica,sans-serif;font-size:14px;'
	'line-height:1.55;color:#1f1f1f">'
	'<b style="color:#920C24">How to log in</b><br>'
	"Login ID: your CLAT Admit Card Number <b>{{ doc.admit_card_number }}</b><br>"
	"<b>First time:</b> enter your Admit Card Number and click <i>Email me the link</i>; set a password "
	"of your choice from the link we send to this email address.<br>"
	"<b>After that:</b> log in with your Admit Card Number and that password. If you forget it, "
	"use <i>Forgot password?</i> on the login page."
	"</td></tr></table>"
)
LOGIN_HINT = (
	'<p style="font-size:13px;color:#3b3b3b;margin:0 0 14px">Log in with your CLAT Admit Card Number '
	"<b>{{ doc.admit_card_number }}</b> and your portal password (first time: enter your Admit Card Number "
	"and set a password from the link we email you).</p>"
)
# Wording of the first-time login before 2026-12-14 (date of birth), replaced in saved templates by
# the clat_login_without_dob patch (exact text only: templates the office reworded stay as they are).
LOGIN_TEXT_UPGRADES = [
	(
		"<b>First time:</b> enter your Admit Card Number, confirm your date of birth as given in your "
		"CLAT application, and set a password of your choice.<br>",
		"<b>First time:</b> enter your Admit Card Number and click <i>Email me the link</i>; set a password "
		"of your choice from the link we send to this email address.<br>",
	),
	(
		"(first time: confirm your date of birth and set a password)",
		"(first time: enter your Admit Card Number and set a password from the link we email you)",
	),
]


def upgrade_login_text():
	"""Patch helper: the first-time login no longer asks for the date of birth (see LOGIN_TEXT_UPGRADES)."""
	for _field, (name, _subject, _body) in TEMPLATES.items():
		current = frappe.db.get_value("Email Template", name, "response_html")
		if not current:
			continue
		upgraded = current
		for old, new in LOGIN_TEXT_UPGRADES:
			upgraded = upgraded.replace(old, new)
		if upgraded != current:
			frappe.db.set_value("Email Template", name, "response_html", upgraded)


LOGIN_UPGRADES = [
	(button("Fill the Admission Form"), button("Log in and Fill the Admission Form") + LOGIN_BOX),
	*[
		(button(label), button(label) + LOGIN_HINT)
		for label in (
			"Pay the University Fee",
			"Open Your Admission Form",
			"Upload Documents",
			"Upload Class XII Marksheet",
		)
	],
]


def with_buttons(html: str) -> str:
	for old, new in LINK_UPGRADES + LOGIN_UPGRADES:
		if old in html and new not in html:
			html = html.replace(old, new)
	return html


def upgrade_links_to_buttons():
	"""Patch helper: turn the original links in saved CLAT templates into buttons. Templates the
	office has reworded keep their text; only the exact original link markup is replaced."""
	for _field, (name, _subject, _body) in TEMPLATES.items():
		if not frappe.db.exists("Email Template", name):
			continue
		current = frappe.db.get_value("Email Template", name, "response_html") or ""
		upgraded = with_buttons(current)
		if upgraded != current:
			frappe.db.set_value("Email Template", name, "response_html", upgraded)


# ---------------------------------------------------------------------- mail templates
# Wording follows the Admissions Office drafts (~/Desktop/SLCM/CLAT, 2026 cycle): the Welcome
# Message (BA LLB / LLM), the interview cover mail, the Provisional Verification letter and
# the Payment Gateway mail. Mails with no draft use the same voice. Every portal link is the login
# page: the candidate logs in with the admit card (LOGIN_BOX / LOGIN_HINT).
# Closing of the 2027 acknowledgement drafts: contact line, then the office block with mail | website.
CONTACT_US = (
	'<p>{lead} <a href="mailto:{{ settings.admissions_email }}">{{ settings.admissions_email }}</a>.</p>\n'
)
SIGN_OFFICE = (
	"<p>{greeting}<br>Admissions Office<br>{{ settings.university_name }}, Bengaluru<br>"
	'<a href="mailto:{{ settings.admissions_email }}">{{ settings.admissions_email }}</a> | '
	'<a href="https://www.nls.ac.in">www.nls.ac.in</a></p>\n'
)
SIGN_PLAIN = "<p>{{ (settings.signature or 'Admissions Office').replace('\\n', '<br>') }}</p>"
HELP = "<p>In case of any difficulty, you can email {{ settings.admissions_email }}.</p>"


def _form(programme_html, link_line, accommodation):
	return (
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Congratulations on being provisionally selected to the """
		+ programme_html
		+ """ programme at the {{ settings.university_name }} ({{ settings.university_short_name }}), Bengaluru.</p>
<p>We are delighted to welcome you to the {{ settings.university_short_name }} community and look forward to your contributions to the intellectual and cultural life of our University. At {{ settings.university_short_name }}, you will become part of a vibrant and lifelong network of scholars, alumni, and students who are making a meaningful impact in India and around the world.</p>
<p>You are requested to fill up this {{ settings.university_short_name }} Application Form."""
		+ link_line
		+ "</p>"
		+ button("Log in and Fill the Admission Form")
		+ LOGIN_BOX
		+ """
<p>Please refer to the attached admission notification, which sets out steps for the online document verification process at {{ settings.university_short_name }} and the documents you have to upload while filling up this form. We request you to upload the documents by <b>{{ fmt_datetime(round.form_deadline) }}</b>. In case of any difficulty in submission of documents, you can email {{ settings.admissions_email }}.</p>
{% if fee_details_url or settings.financial_aid_policy_url %}<p>{% if fee_details_url %}The details of the fees of the {{ programme_name }} Programme can be found <a href="{{ fee_details_url }}">here</a>. {% endif %}{% if settings.financial_aid_policy_url %}Those interested in financial aid may refer to <a href="{{ settings.financial_aid_policy_url }}">this page</a> for {{ settings.university_short_name }} Financial Aid Policy. {% endif %}{% if financial_aid_form_url %}Candidates may apply for financial aid through <a href="{{ financial_aid_form_url }}">this application form</a>. Please fill up the form with the same email address that has been registered with CLAT {{ round.clat_year }} in your application form.{% endif %}</p>{% endif %}
<p>You will receive a separate email with your scheduled interview slot for the online document verification, along with a {{ settings.meeting_platform or 'Zoom' }} meeting link. Please ensure you join the meeting at the designated time and have the original copies of all documents submitted on the portal ready for verification. While the verification itself may take no more than five minutes, you may need to remain available online for the entire duration of the assigned time slot.</p>
"""
		+ accommodation
		+ """
{% if settings.faq_url %}<p>For questions on counselling and online verification process, you may refer to the <a href="{{ settings.faq_url }}">FAQ page</a>.</p>{% endif %}
<p>We look forward to welcoming you to the University.</p>
"""
		+ SIGN
	)


ACCOMMODATION_UG = """<p>All outstation candidates selected for the B.A., LL.B. (Hons.) Programme shall be provided residential accommodation. Candidates whose CLAT {{ round.clat_year }} Admit Card shows a Bengaluru address will be treated as Bengaluru residents, and they will not be given residential accommodation.</p>"""
ACCOMMODATION_PG = """<p>Outstation students admitted into the LL.M. programme shall be provided with off-campus accommodation only if accommodation is available. The process of application for accommodation shall be notified later after the completion of the first round of counselling. Candidates whose CLAT {{ round.clat_year }} Admit Card shows a Bengaluru address will be treated as Bengaluru residents, and they will not be given any residential accommodation. Accommodation may be provided to students who have benchmark locomotive disabilities.</p>"""


def _acceptance(notification, qualifying, consortium, deadline_tail):
	"""The 2027 "Provisional Verification of documents" drafts (BA LLB / LLM).

	notification: the notification's title; consortium: how the draft names the Consortium in the
	conditions; deadline_tail: Jinja for the fee deadline after the notification (BA LLB
	" [1700 hours, March 15, 2027]", LLM " \u2013 1700 hours, March 15, 2027.")."""
	return (
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is to inform you that you have been provisionally accepted for admission to the {{ programme_name }} Programme at {{ settings.university_name }} in furtherance of the CLAT {{ round.clat_year }} Admissions Counselling Process after provisional verification of documents through an online process.</p>
{% if round.confirmation_fee_deadline %}<p>You are directed to pay the confirmation fee on the CLAT Consortium of NLUs Portal within the deadline stipulated by CLAT Consortium of NLUs: <b>{{ fmt_on(round.confirmation_fee_deadline) }}</b>.</p>{% endif %}
<p><b>The payment of the University Fee shall be enabled{% if round.fee_opens_on %} by evening of {{ fmt_date(round.fee_opens_on) }}{% endif %}. A separate email shall be sent to you with the link for payment of fees. You are required to pay the fees</b> within the deadline stipulated in the {{ settings.university_short_name }} """
		+ notification
		+ "{% if round.notification_date %}, dated {{ fmt_date(round.notification_date) }}{% endif %}"
		+ "{% if round.fee_deadline %}"
		+ deadline_tail
		+ "{% else %}.{% endif %}"
		+ """</p>
<p>This admission is provisional and is subject to</p>
<ul>
<li>Payment of Confirmation Fees to """
		+ consortium
		+ """{% if round.confirmation_fee_deadline %} <b>by {{ fmt_on(round.confirmation_fee_deadline) }}</b>{% endif %}</li>
<li>Payment of full fees to the University{% if round.fee_deadline %} by <b>{{ fmt_datetime(round.fee_deadline) }}.</b>{% else %}.{% endif %}</li>
<li>Verification of original documents during admission registration and onboarding; and</li>
<li>Attainment of the stipulated minimum percentage of marks in the qualifying examination ["""
		+ qualifying
		+ """].</li>
</ul>
<p>In the event of any discrepancy in the documents or information provided by you, {{ settings.university_short_name }} reserves the right to cancel this provisional admission and take appropriate action.</p>
"""
		+ SIGN_PLAIN
	)


def _fee(deadline, freeze_deadline, qualifying):
	"""The 2027 "University fees email" drafts (BA LLB / LLM).

	deadline: Jinja for the fee deadline (BA LLB "1700 hours (5 pm), March 15, 2027", LLM
	"1700 hours, March 15, 2027"); freeze_deadline: the same, date first, for the Freeze Option line."""
	return (
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Congratulations!</p>
<p>As communicated to you, you have been provisionally accepted for admission to the {{ programme_name }} Programme at {{ settings.university_name }} in furtherance of the CLAT {{ round.clat_year }} Admissions Counselling Process after provisional verification of documents through an online process.</p>
<p>Pursuant to the {{ settings.university_short_name }} Admission Notification and the instructions issued by the CLAT Consortium of NLUs, you are required to pay the university <b>fees</b> before <b>"""
		+ deadline
		+ """ through this payment gateway:</b></p>"""
		+ button("Pay the University Fee")
		+ LOGIN_HINT
		+ """
<p><b>All candidates who select the Freeze Option during the counselling process must pay the University Fee on or before """
		+ freeze_deadline
		+ """,</b> <u>regardless of whether they have applied for financial aid or not</u>. Failure to pay the fees by the due date (i.e., {{ fmt_date(round.fee_deadline) }}) will result in the cancellation of provisional admission.</p>
<p>It is reiterated that your admission to the {{ programme_name }} Programme is provisional and is subject to</p>
<ul>
<li>Payment of fees to the University by <b>"""
		+ deadline
		+ """.</b></li>
<li>Verification of original documents during admission registration and onboarding; and</li>
<li>Attainment of the stipulated minimum percentage of marks in the qualifying examination ["""
		+ qualifying
		+ """].</li>
</ul>
<p>In case of any discrepancy in documents or any other information by you, {{ settings.university_short_name }} reserves the right to cancel the admission and take appropriate action.</p>
"""
		+ SIGN_PLAIN
	)


TEMPLATES = {
	"tpl_form_ug": (
		"CLAT - Admission Form (BA LLB)",
		"CLAT {{ round.clat_year }}: Provisional Allotment to B.A., LL.B. (Hons.) Programme at {{ settings.university_short_name }}",
		_form("5-year B.A., LL.B. (Hons.)", "", ACCOMMODATION_UG),
	),
	"tpl_form_pg": (
		"CLAT - Admission Form (LLM)",
		"CLAT {{ round.clat_year }}: Provisional Allotment to LL.M. Programme at {{ settings.university_short_name }}",
		_form("LL.M.", " Please find below the Link to the Application Form.", ACCOMMODATION_PG),
	),
	"tpl_form_reminder": (
		"CLAT - Form Reminder",
		"Reminder \u2013 Mandatory Information Submission on Admission Portal",
		# wording: the 2027 Admissions Office draft "Reminder to fill the details"
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is a reminder regarding your provisional allotment to the {{ settings.university_name }} ({{ settings.university_short_name }}), Bengaluru.</p>
<p>If you have not yet submitted the mandatory details on the admission portal, please log in immediately to complete your details and upload all necessary supporting documents. Completing this step is essential to proceed with the next process.</p>
"""
		+ button("Log in and Complete Your Form")
		+ LOGIN_HINT
		+ """
<p>Please submit your information and upload the required documents {% if round.form_deadline %}before <b>{{ fmt_on(round.form_deadline) }}</b>{% else %}at the earliest{% endif %}.</p>
<p>For questions regarding the counseling and verification process, you may refer to the {% if settings.faq_url %}<a href="{{ settings.faq_url }}">FAQs</a>{% else %}FAQs{% endif %} or contact <a href="mailto:{{ settings.admissions_email }}">{{ settings.admissions_email }}</a>.</p>
<p>Best regards,<br>Admissions Office<br>{{ settings.university_name }}, Bengaluru</p>
""",
	),
	"tpl_interview": (
		"CLAT - Interview Schedule",
		"CLAT {{ round.clat_year }}: Online Document Verification Interview{{ ' - ' ~ fmt_date(doc.interview_date) if doc.interview_date }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is with reference to your provisional selection to {{ settings.university_name }} ({{ settings.university_short_name }}) against the {{ round.allotment_list }} Allotment List of CLAT {{ round.clat_year }} published by CLAT Consortium of NLUs.</p>
<p>In furtherance of the {% if notification_url %}<a href="{{ notification_url }}">Admission Notification</a>{% else %}Admission Notification{% endif %} published on the {{ settings.university_short_name }} Website, you are hereby informed that your interview on {{ settings.meeting_platform or 'Zoom' }} is scheduled for <b>{{ fmt_date(doc.interview_date) }}</b>.</p>
<p>Please find below the {{ settings.meeting_platform or 'Zoom' }} meeting details:</p>
<p><b>Meeting link:</b> {% if doc.meeting_link %}<a href="{{ doc.meeting_link }}">{{ doc.meeting_link }}</a>{% else %}will be shared separately{% endif %}<br>
<b>Meeting ID:</b> {{ doc.meeting_id or '-' }}<br>
<b>Passcode:</b> {{ doc.meeting_passcode or '-' }}<br>
<b>Time Slot:</b> {{ doc.interview_time or '-' }}</p>
{% if doc.meeting_link %}"""
		+ button("Join the Meeting", "{{ doc.meeting_link }}")
		+ """{% endif %}
<p>You are required to join the {{ settings.meeting_platform or 'Zoom' }} meeting room at the notified slot and wait in the waiting room. <b><u>Though each interview may not take longer than 5 minutes, you may be required to be online for the duration of the slot notified.</u></b></p>
<p>Please note that you would have received an email with the link to the Application Form. Please check the spam folder if the above mail is not in the inbox of your email account.</p>
<p>Please follow the instructions provided therein and in the Admission Notification to complete the process of uploading required documents before the scheduled interview. The Application Form is on the admission portal: <a href="{{ portal_link }}">{{ portal_link }}</a></p>
"""
		+ LOGIN_HINT
		+ SIGN,
	),
	"tpl_deficiency": (
		"CLAT - Returned for Correction",
		"CLAT {{ round.clat_year }}: Document Verification Status \u2013 Action Required",
		# wording: the Admissions Office draft "Email Template - Document Returned for correction"
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Thank you for submitting your application for admission to the {{ settings.university_name }} ({{ settings.university_short_name }}), Bengaluru.</p>
<p>During the online document verification process, certain uploaded documents were found to require correction before your application can proceed further. Please re-upload clear and valid copies of the following document(s):</p>
<ul>{% for line in (doc.deficiency_details or '').split('\\n') %}{% set item = line.strip().lstrip('-*').strip() %}{% if item %}<li>{{ item | e }}</li>{% endif %}{% endfor %}</ul>
<p><b>Steps for Re-uploading Documents</b></p>
<ul>
<li>Log in to the Admissions Portal using your registered credentials (your CLAT Admit Card Number <b>{{ doc.admit_card_number }}</b> and your portal password): <a href="{{ portal_link }}">{{ portal_link }}</a></li>
<li>Navigate to the Documents section of your application form.</li>
<li>Replace the flagged file(s) with clear, high-resolution scanned original copies meeting the specified criteria.</li>
<li>Review your submission carefully and click <b>Submit Corrected Documents</b>.</li>
</ul>
"""
		+ button("Go to the Admissions Portal")
		+ """
<p><b>Important Deadline</b></p>
{% if doc.correction_deadline %}<p>We request you to upload the corrected documents by <b>{{ fmt_datetime(doc.correction_deadline) }}</b>. Please note that failure to submit valid documents prior to the deadline may affect your provisional allotment.</p>{% else %}<p>We request you to upload the corrected documents at the earliest. Please note that failure to submit valid documents in time may affect your provisional allotment.</p>{% endif %}
<p>In case of any difficulty or if you have any questions regarding the online verification process, please feel free to email <a href="mailto:{{ settings.admissions_email }}">{{ settings.admissions_email }}</a>.</p>
<p>Sincerely,<br>Admissions Office<br>{{ settings.university_name }}, Bengaluru</p>
""",
	),
	"tpl_acceptance_ug": (
		"CLAT - Provisional Acceptance (BA LLB)",
		"Provisional Verification of Documents for Admission into the B.A., LL.B. (Hons.) Programme",
		_acceptance(
			"Notification on Admission to First Year of the B.A., LL.B. (Hons.) Programme",
			"Class XII or equivalent examination",
			"CLAT Consortium of NLUs",
			" <b>[{{ fmt_datetime(round.fee_deadline) }}]</b>",
		),
	),
	"tpl_acceptance_pg": (
		"CLAT - Provisional Acceptance (LLM)",
		"Provisional Verification of Documents for Admission into the LL.M. Programme",
		_acceptance(
			"Notification on Admission to LLM Programme",
			"LLB or equivalent examination",
			"Consortium of NLUs",
			" \u2013 <b>{{ fmt_datetime(round.fee_deadline) }}.</b>",
		),
	),
	"tpl_fee_ug": (
		"CLAT - University Fee Payment (BA LLB)",
		"CLAT {{ round.clat_year }}: Payment of University Fee - B.A., LL.B. (Hons.)",
		_fee(
			"{{ fmt_datetime_ampm(round.fee_deadline) }}",
			"{{ fmt_date_time_ampm(round.fee_deadline) }}",
			"Class XII or equivalent examination",
		),
	),
	"tpl_fee_pg": (
		"CLAT - University Fee Payment (LLM)",
		"CLAT {{ round.clat_year }}: Payment of University Fee - LL.M.",
		# the LLM draft repeats "[Class XII ...]" from the BA LLB mail; LLM admission rests on the LLB
		# (the LLM acceptance draft says "[LLB or equivalent examination]")
		_fee(
			"{{ fmt_datetime(round.fee_deadline) }}",
			"{{ fmt_date(round.fee_deadline) }}, {{ fmt_time(round.fee_deadline) }}",
			"LLB or equivalent examination",
		),
	),
	"tpl_fee_reminder": (
		"CLAT - Fee Payment Reminder",
		"Reminder: University Fee due by {{ fmt_datetime(round.fee_deadline) }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is a reminder that, as communicated to you, you are required to pay the University Fee of <b>{{ fmt_money(doc.net_fee_payable) }}</b> for your provisional admission to the {{ programme_name }} Programme before <b>{{ fmt_datetime(round.fee_deadline) }}</b>{% if days_left is defined %} ({{ days_left }} day(s) left){% endif %} through the payment gateway.</p>
"""
		+ button("Pay the University Fee")
		+ LOGIN_HINT
		+ """
<p>Failure to pay the fees by the due date will result in the cancellation of provisional admission. Please ignore this email if you have already paid.</p>
"""
		+ SIGN,
	),
	"tpl_fee_received": (
		"CLAT - Fee Received",
		"CLAT {{ round.clat_year }}: University Fee received",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is to acknowledge the receipt of the University Fee of <b>{{ fmt_money(doc.fee_paid_amount) }}</b>{% if doc.payment_reference %} (reference: {{ doc.payment_reference | e }}){% endif %} towards your admission to the {{ programme_name }} Programme at {{ settings.university_name }}.</p>
<p>It is reiterated that your admission is provisional and is subject to verification of original documents during admission registration and onboarding{% if round.reporting_date %} on <b>{{ fmt_date(round.reporting_date) }}</b>{% endif %}, and attainment of the stipulated minimum percentage of marks in the qualifying examination. Details of the reporting will be sent to you separately.</p>
"""
		+ SIGN,
	),
	"tpl_offline_payment_accepted": (
		"CLAT - Part Payment Received",
		"CLAT {{ round.clat_year }}: University Fee part payment received",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is to acknowledge the receipt of {% if offline_payment %}<b>{{ fmt_money(offline_payment.amount) }}</b> (Transaction ID / UTR: {{ offline_payment.utr | e }}, receipt no. {{ offline_payment.receipt_number | e }}){% else %}your bank transfer{% endif %} towards the University Fee for the {{ programme_name }} Programme. The Electronic Fee Receipt is attached.</p>
<p>Received so far: <b>{{ fmt_money(doc.offline_received) }}</b> of {{ fmt_money(doc.net_fee_payable) }}. Balance still to be paid: <b>{{ fmt_money((doc.net_fee_payable or 0) - (doc.offline_received or 0)) }}</b>{% if round.fee_deadline %}, by <b>{{ fmt_datetime(round.fee_deadline) }}</b>{% endif %}. After transferring the balance, please submit its details with the proof of payment on the admission portal.</p>
"""
		+ button("Open the admission portal")
		+ HELP
		+ SIGN,
	),
	"tpl_offline_payment_rejected": (
		"CLAT - Offline Payment Not Accepted",
		"CLAT {{ round.clat_year }}: University Fee payment details not accepted",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>We could not accept the offline payment details you submitted on the admission portal{% if offline_payment %} (Transaction ID / UTR: <b>{{ offline_payment.utr | e }}</b>, amount {{ fmt_money(offline_payment.amount) }}){% endif %}.</p>
{% if offline_payment and offline_payment.office_remarks %}<p><b>Reason:</b> {{ offline_payment.office_remarks | e }}</p>{% endif %}
<p>Please log in to the admission portal and submit the correct payment details with the proof of payment, or pay the University Fee online{% if round.fee_deadline %} by <b>{{ fmt_datetime(round.fee_deadline) }}</b>{% endif %}.</p>
"""
		+ button("Open the admission portal")
		+ HELP
		+ SIGN,
	),
	# a candidate's request to change a locked portal field (field_changes.py)
	"tpl_change_request_office": (
		"CLAT - Change Request Received (office)",
		"CLAT: {{ doc.candidate_name | e }} ({{ doc.admit_card_number }}) asks to change {{ change_request.field_label | e }}",
		"""
<p>{{ doc.candidate_name | e }} (CLAT Admit Card {{ doc.admit_card_number }}, {{ round.name | e }}) has asked to change a field given by the Consortium.</p>
<p><b>Field:</b> {{ change_request.field_label | e }}<br><b>Value now:</b> {{ change_request.current_value | e }}</p>
<p><b>Reason given:</b><br>{{ change_request.reason | e }}</p>
<p>Approve or reject it in the CLAT office app: <a href="{{ office_link }}">{{ office_link }}</a></p>
""",
	),
	"tpl_change_request_decided": (
		"CLAT - Change Request Decided",
		"CLAT {{ round.clat_year }}: your request to change {{ change_request.field_label | e }} was {{ change_request.status | lower }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
{% if change_request.status == "Approved" %}
<p>Your request to change <b>{{ change_request.field_label | e }}</b> has been approved. Please log in to the admission portal, change it on your Application Form and save the form{% if round.form_deadline %} by <b>{{ fmt_datetime(round.form_deadline) }}</b>{% endif %}.</p>
{% if change_request.decision_note %}<p><b>Note from the Admissions Office:</b> {{ change_request.decision_note | e }}</p>{% endif %}
{% else %}
<p>Your request to change <b>{{ change_request.field_label | e }}</b> could not be approved, so it stays as given in your CLAT record.</p>
<p><b>Reason:</b> {{ change_request.decision_note | e }}</p>
{% endif %}
"""
		+ button("Open the admission portal")
		+ HELP
		+ SIGN,
	),
	"tpl_cancellation": (
		"CLAT - Admission Cancelled",
		"CLAT {{ round.clat_year }}: Your provisional admission to {{ settings.university_short_name }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is to inform you that your provisional admission to the {{ programme_name }} Programme at {{ settings.university_name }} in furtherance of the CLAT {{ round.clat_year }} Admissions Counselling Process stands <b>{% if doc.status == 'Withdrawn' %}withdrawn{% elif doc.status == 'Rejected' %}rejected{% else %}cancelled{% endif %}</b>.</p>
{% if doc.cancellation_reason %}<p>Reason: {{ doc.cancellation_reason | e }}</p>{% endif %}
"""
		+ HELP
		+ SIGN,
	),
	"tpl_reporting": (
		"CLAT - Reporting Day",
		"CLAT {{ round.clat_year }}: Reporting for admission registration{{ ' on ' ~ fmt_date(round.reporting_date) if round.reporting_date }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Welcome to {{ settings.university_short_name }}! You are required to report at <b>{{ round.reporting_venue or settings.university_name }}</b>{% if round.reporting_date %} on <b>{{ fmt_date(round.reporting_date) }}</b>{% endif %} with at least one parent for the verification of original documents and completion of admission-related processes. Your admission becomes final only after this verification.</p>
<p>Please bring the originals of every document you uploaded on the portal, along with one set of self-attested copies.</p>
{% if doc.programme_level != 'PG' and doc.accommodation_eligible %}<p>Residential accommodation will be provided to you on campus.</p>{% elif doc.is_bengaluru_resident == 'Yes' %}<p>As your CLAT Admit Card shows a Bengaluru address, you are treated as a Bengaluru resident and will not be given residential accommodation.</p>{% endif %}
{% if round.orientation_date %}<p>Orientation begins on {{ fmt_date(round.orientation_date) }}. The detailed schedule will be notified separately.</p>{% endif %}
"""
		+ SIGN,
	),
	"tpl_form_received": (
		"CLAT - Form Received",
		"CLAT {{ round.clat_year }}: Confirmation of Application Details & Document Submission \u2013 {{ settings.university_short_name }}",
		# wording: the 2027 Admissions Office draft "Docs submission acknowledgement"
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Thank you for completing your mandatory information and uploading your supporting documents on the {{ settings.university_name }} ({{ settings.university_short_name }}) Admissions Portal. We have successfully received your information for the Provisional admission to the {{ '5-year ' if doc.programme_level != 'PG' }}{{ programme_name }} programme.</p>
<p>What Happens Next?</p>
<ul>
<li><b>Document Scrutiny:</b> Our admissions team is currently reviewing your uploaded documents.</li>
<li><b>Online Verification Schedule:</b> Once your documents are verified, you will receive a separate email containing your scheduled Online interview slot along with the meeting details and access link.</li>
<li><b>Document Corrections (If Applicable):</b> If any of your uploaded files are unclear or require resubmission, you will be notified via the admissions portal and an email to your registered mail ID with instructions on how to re-upload them on the portal.</li>
</ul>
<p>Note:</p>
<ul>
<li>Regularly check your admissions portal or your registered email inbox (including the spam/junk folder) for updates regarding your online verification slot.</li>
<li>Ensure you have original physical copies of all uploaded documents ready during your scheduled online interview.</li>
</ul>
"""
		+ button("View Your Application")
		+ LOGIN_HINT
		+ CONTACT_US.replace(
			"{lead}", "If you face any issues or have questions, please feel free to reach out to us at"
		)
		+ SIGN_OFFICE.replace("{greeting}", "Regards,"),
	),
	"tpl_corrections_received": (
		"CLAT - Corrections Received",
		"CLAT {{ round.clat_year }}: Acknowledgement of Corrected Document Submission \u2013 {{ settings.university_short_name }}",
		# wording: the 2027 Admissions Office draft "Receipt of Corrected Documents". The interview line is
		# for candidates still waiting for a slot; one already interviewed is told the result follows.
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Thank you for re-uploading your corrected document(s) on the {{ settings.university_name }} ({{ settings.university_short_name }}) Admissions Portal. We have successfully received your updated submission for your CLAT {{ round.clat_year }} provisional admission application.</p>
<p>Our admissions team will verify your re-uploaded files{% if not doc.interview_date %} and after successful verification, you will receive an email containing your scheduled online interview slot along with the {{ settings.meeting_platform or 'Zoom' }} meeting link and access details{% else %} and you will be informed of the outcome by email{% endif %}. If any file remains unclear or requires additional clarification, you will be notified via the admissions portal and an email to your registered address.</p>
<p>Note:</p>
<ul>
<li>Check your admissions portal account and registered email inbox (including spam/junk folders) regularly for updates regarding your verification status{{ ' and interview schedule' if not doc.interview_date }}.</li>
<li>Ensure you have the original physical copies of all uploaded documents ready and accessible{{ ' during your scheduled online interview' if not doc.interview_date }}.</li>
</ul>
"""
		+ button("View Your Application")
		+ LOGIN_HINT
		+ CONTACT_US.replace(
			"{lead}",
			"If you encounter any issues or have questions regarding the verification process, please feel free to contact us at",
		)
		+ SIGN_OFFICE.replace("{greeting}", "Sincerely,"),
	),
	"tpl_xii_reminder": (
		"CLAT - Class XII Marksheet Reminder",
		"Reminder: submit your Class XII marksheet{% if round.class_xii_deadline %} by {{ fmt_date(round.class_xii_deadline) }}{% endif %}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Your admission to the {{ programme_name }} Programme was made on the basis of the Annexure-I declaration. As per your undertaking, you are required to submit your Class XII marksheet and certificate showing that you meet the eligibility criteria{% if round.class_xii_deadline %} by <b>{{ fmt_date(round.class_xii_deadline) }}</b>{% else %} at the earliest{% endif %}.</p>
"""
		+ button("Upload Class XII Marksheet")
		+ LOGIN_HINT
		+ """
<p>A candidate who fails to meet the criteria or to submit by the deadline withdraws from the programme and forfeits the fees paid.</p>
"""
		+ SIGN,
	),
}


# Stage reminders: starter templates (the office replaces the wording) and rules, all switched off
# until the office sets its own time gaps in CLAT Admission Settings > Automation.
REMINDER_TEMPLATES = {
	"CLAT - Interview Reminder": (
		"Reminder: your online verification interview on {{ fmt_date(doc.interview_date) }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is a reminder that your online document verification interview is scheduled on <b>{{ fmt_date(doc.interview_date) }}</b>, <b>{{ doc.interview_time }}</b>.</p>
<p>Meeting link: {% if doc.meeting_link %}<a href="{{ doc.meeting_link }}">{{ doc.meeting_link | e }}</a>{% endif %}<br>Meeting ID: {{ doc.meeting_id or "-" }} · Passcode: {{ doc.meeting_passcode or "-" }}</p>
<p>Please join at your slot, wait in the waiting room and keep the originals of all uploaded documents ready.</p>
"""
		+ SIGN,
	),
	"CLAT - Correction Reminder": (
		"Reminder: upload the corrected documents by {{ fmt_datetime(doc.correction_deadline) }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is a reminder that some of your documents were returned for correction. Please log in to the admission portal and upload clear, valid copies{% if doc.correction_deadline %} by <b>{{ fmt_datetime(doc.correction_deadline) }}</b>{% endif %}, then use Submit Corrected Documents.</p>
"""
		+ button("Log in and Upload")
		+ """<p>Failure to submit valid documents before the deadline may affect your provisional allotment.</p>"""
		+ SIGN,
	),
	"CLAT - Consortium Fee Reminder": (
		"Reminder: pay the Confirmation Fee on the CLAT Consortium portal",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Your documents have been provisionally verified. This is a reminder to pay the Confirmation Fee on the CLAT Consortium of NLUs portal{% if round.confirmation_fee_deadline %} by <b>{{ fmt_on(round.confirmation_fee_deadline) }}</b>{% endif %}. Once the Admissions Office has confirmed it, the University Fee payment link will be sent to you.</p>
"""
		+ SIGN,
	),
	"CLAT - Reporting Day Reminder": (
		"Reminder: Reporting Day on {{ fmt_date(round.reporting_date) }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is a reminder that the Reporting Day is <b>{{ fmt_date(round.reporting_date) }}</b>{% if round.reporting_venue %} at {{ round.reporting_venue | e }}{% endif %}. Please report with at least one parent and the originals of all documents you uploaded.</p>
"""
		+ SIGN,
	),
}
REMINDER_RULES = [
	# stage, timing, deadline, days, template
	("Form Sent", "Days before a deadline", "Form deadline", "2, 0", "CLAT - Form Reminder"),
	("Interview Scheduled", "Days before a deadline", "Interview date", "1", "CLAT - Interview Reminder"),
	(
		"Returned for Correction",
		"Days before a deadline",
		"Correction deadline",
		"1",
		"CLAT - Correction Reminder",
	),
	(
		"Provisionally Verified",
		"Days before a deadline",
		"Consortium confirmation fee deadline",
		"1",
		"CLAT - Consortium Fee Reminder",
	),
	("Fee Paid", "Days before a deadline", "Reporting Day", "3", "CLAT - Reporting Day Reminder"),
]


# The Admissions Office's process (2026-12-14): the CLAT list arrives ~10:00, candidates get the login
# mail by ~12:00 and have 24 hours (form deadline 12:00 the next day); the first reminder goes the same
# evening to those who have not filled the form. On by default (confirmed by the office).
FORM_EVENING_REMINDER = {
	"enabled": 1,
	"stage": "Form Sent",
	"timing": "Days after reaching the stage",
	"days": "0",
	"send_time": "20:00:00",
	"email_template": "CLAT - Form Reminder",
	"note": "First reminder: same day at 20:00 to candidates who have not submitted the form (login mail ~12:00).",
}


def add_form_evening_reminder(settings) -> bool:
	"""Add the same-evening form reminder once (the office may change or switch it off later)."""
	for r in settings.reminder_rules or []:
		if r.stage == "Form Sent" and r.timing == "Days after reaching the stage" and r.send_time:
			return False
	if not frappe.db.exists("Email Template", FORM_EVENING_REMINDER["email_template"]):
		return False
	settings.append("reminder_rules", FORM_EVENING_REMINDER)
	return True


def apply_reminder_defaults(settings) -> bool:
	"""Starter reminder templates, and the starter rules (off) when the table was never filled."""
	for name, (subject, body) in REMINDER_TEMPLATES.items():
		if not frappe.db.exists("Email Template", name):
			frappe.get_doc(
				{
					"doctype": "Email Template",
					"name": name,
					"subject": subject,
					"use_html": 1,
					"response_html": with_buttons(body.strip()),
					"enabled": 1,
				}
			).insert(ignore_permissions=True)  # setup: runs from a patch
	if settings.reminder_rules:  # the office's rules (apply_defaults runs only from patches)
		return False
	for stage, timing, deadline, days, template in REMINDER_RULES:
		if frappe.db.exists("Email Template", template):
			settings.append(
				"reminder_rules",
				{
					"enabled": 0,
					"stage": stage,
					"timing": timing,
					"deadline": deadline,
					"days": days,
					"email_template": template,
					"note": "Starter rule: set the time gap and wording, then switch it on.",
				},
			)
	add_form_evening_reminder(settings)
	return True


# The undertakings named by the Admissions Office (last year's forms to be attached). Created hidden:
# candidates see none of them until the office switches "Show to candidates" on (e.g. May 2027).
UNDERTAKINGS = [
	("Residence Life Undertaking", "Upload signed copy", 1),
	("Disciplinary Undertaking", "Upload signed copy", 2),
	("Medical Fitness Certificate", "Upload signed copy", 3),
	("Residence Life Application Form", "Upload signed copy", 4),
	("Anti-Ragging Undertaking", "Upload signed copy", 5),
]


def apply_undertaking_defaults():
	if not frappe.db.table_exists("CLAT Undertaking"):
		return
	for title, response, order in UNDERTAKINGS:
		if not frappe.db.exists("CLAT Undertaking", title):
			frappe.get_doc(
				{
					"doctype": "CLAT Undertaking",
					"undertaking_title": title,
					"enabled": 1,
					"show_on_portal": 0,
					"show_from_stage": "Fee Paid onward",
					"response_type": response,
					"is_mandatory": 1,
					"sort_order": order,
					"content": "<p>Download the form, fill it in, sign it and upload the signed copy.</p>",
				}
			).insert(ignore_permissions=True)  # setup: runs from a patch


# The two programmes CLAT admission started with. A fresh site gets them (with their mails); further
# programmes are added as CLAT Programme records by the office.
DEFAULT_PROGRAMMES = {
	"BA LLB": {"programme_name": "B.A., LL.B. (Hons.)", "programme_level": "UG"},
	"LLM": {"programme_name": "LL.M.", "programme_level": "PG"},
}
# The programme's own pages on the NLSIU website (2026-12-28), cards on the portal Overview: Admission
# (notifications, FAQs on admission documents, University housing) and Fees.
DEFAULT_PROGRAMME_LINKS = {
	"BA LLB": {
		"admission_info_url": "https://www.nls.ac.in/programme/ba-llb-hons/#admission",
		"fee_details_url": "https://www.nls.ac.in/programme/ba-llb-hons/#fees",
	},
	"LLM": {
		"admission_info_url": "https://www.nls.ac.in/programme/llm/#admission",
		"fee_details_url": "https://www.nls.ac.in/programme/llm/#fees",
	},
}
# Financial aid, the same for every programme (CLAT Admission Settings), also cards on the Overview
DEFAULT_AID_LINKS = {
	"aid_policy_url": "https://www.nls.ac.in/information/students/financial-aid-for-students/financial-aid-policy/",
	"aid_faq_url": "https://www.nls.ac.in/information/students/financial-aid-for-students/"
	"frequently-asked-questions-faqs-university-financial-aid/",
}
# Finance's CLAT fee sheet (2026-12-18): the default Fee Structure of BA LLB and LLM, editable on the
# programme. (Category, Allotted Category, Admission, Tuition and Facilities, Housing, Student
# Refundable Deposit, Less: Counselling Registration, Less: Confirmation); totals fill in on save.
DEFAULT_FEE_STRUCTURE = [
	("General/OBC/BC/EWS/PwD/SC/ST", "General", 13900, 318200, 132800, 23700, 30000, 20000),
	("General", "KA-Students", 13900, 318200, 132800, 23700, 30000, 20000),
	("OBC/BC/EWS/PwD", "OBC/EWS", 13900, 318200, 132800, 23700, 20000, 20000),
	("OBC/BC/EWS/PwD", "KA-Students", 13900, 318200, 132800, 23700, 20000, 20000),
	("SC/ST", "SC/ST", 13900, 318200, 132800, 18800, 20000, 20000),
	("SC/ST", "KA-Students", 13900, 318200, 132800, 18800, 20000, 20000),
]


def default_fee_rows() -> list[dict]:
	return [
		{
			"fee_category": cat,
			"allotted_category": seat,
			"admission_fee": admission,
			"tuition_fee": tuition,
			"housing_fee": housing,
			"refundable_deposit": deposit,
			"counselling_registration_fee": counselling,
			"confirmation_fee": confirmation,
		}
		for cat, seat, admission, tuition, housing, deposit, counselling, confirmation in DEFAULT_FEE_STRUCTURE
	]


# TEMPLATES keys of the mails that differ per programme -> (default programme, CLAT Programme field)
PROGRAMME_TEMPLATES = {
	"tpl_form_ug": ("BA LLB", "tpl_form"),
	"tpl_form_pg": ("LLM", "tpl_form"),
	"tpl_acceptance_ug": ("BA LLB", "tpl_acceptance"),
	"tpl_acceptance_pg": ("LLM", "tpl_acceptance"),
	"tpl_fee_ug": ("BA LLB", "tpl_fee"),
	"tpl_fee_pg": ("LLM", "tpl_fee"),
}


def apply_programme_defaults():
	"""A site with no CLAT Programme yet gets BA LLB and LLM; the default programmes' empty mail fields
	get their default templates. Programmes the office removed are not brought back."""
	if not frappe.db.table_exists("CLAT Programme"):
		return  # an older patch running before the DocType is synced
	if not frappe.db.count("CLAT Programme"):
		for name, values in DEFAULT_PROGRAMMES.items():
			frappe.get_doc(
				{
					"doctype": "CLAT Programme",
					"short_name": name,
					"enabled": 1,
					"fee_structure": default_fee_rows(),
					**values,
				}
			).insert(ignore_permissions=True)  # setup: runs from a patch
	for key, (programme, field) in PROGRAMME_TEMPLATES.items():
		template = TEMPLATES[key][0]
		if (
			frappe.db.exists("CLAT Programme", programme)
			and frappe.db.exists("Email Template", template)
			and not frappe.db.get_value("CLAT Programme", programme, field)
		):
			frappe.db.set_value("CLAT Programme", programme, field, template)
	apply_portal_links()


def apply_portal_links():
	"""The Overview cards' links: the default programmes' Admission and Fees pages and the financial aid
	policy and FAQs. Fills only empty fields: a link the office set or cleared on purpose is kept once
	saved (an empty programme field is filled again, as the programme's mails are)."""
	if frappe.db.table_exists("CLAT Programme"):
		meta = frappe.get_meta("CLAT Programme")
		for programme, links in DEFAULT_PROGRAMME_LINKS.items():
			if not frappe.db.exists("CLAT Programme", programme):
				continue
			for field, url in links.items():
				if meta.has_field(field) and not frappe.db.get_value("CLAT Programme", programme, field):
					# set directly: saving the programme would re-run its fee and level syncs
					frappe.db.set_value("CLAT Programme", programme, field, url, update_modified=False)
	settings_meta = frappe.get_meta("CLAT Admission Settings")
	saved = {
		r[0]
		for r in frappe.db.sql("select field from `tabSingles` where doctype=%s", "CLAT Admission Settings")
	}
	for field, url in DEFAULT_AID_LINKS.items():
		# only a field never saved: a link the office cleared stays cleared
		if settings_meta.has_field(field) and field not in saved:
			frappe.db.set_single_value("CLAT Admission Settings", field, url)


def apply_defaults():
	"""Create the default Email Templates and fill empty CLAT settings. Safe to run again."""
	settings = frappe.get_single("CLAT Admission Settings")
	changed = False
	for field, (name, subject, body) in TEMPLATES.items():
		if not frappe.db.exists("Email Template", name):
			frappe.get_doc(
				{
					"doctype": "Email Template",
					"name": name,
					"subject": subject,
					"use_html": 1,
					"response_html": with_buttons(body.strip()),
					# CRM's custom "Enabled" field (default 0) marks it Disabled and hides it in pickers
					"enabled": 1,
				}
			).insert(ignore_permissions=True)  # setup: runs from a patch
		if field not in PROGRAMME_TEMPLATES and not settings.get(field):
			settings.set(field, name)
			changed = True
	apply_programme_defaults()

	if not settings.document_requirements:
		for doc_type, applies_to, when, mandatory, guidance in DOCUMENT_REQUIREMENTS:
			settings.append(
				"document_requirements",
				{
					"enabled": 1,
					"document_type": doc_type,
					"applies_to": applies_to,
					"applies_when": when,
					"is_mandatory": mandatory,
					"guidance": guidance,
				},
			)
		changed = True
	changed = apply_reminder_defaults(settings) or changed
	if not settings.verifier_checklist:
		settings.verifier_checklist = VERIFIER_CHECKLIST.strip()
		changed = True

	defaults = {
		"university_name": "National Law School of India University",
		"university_short_name": "NLSIU",
		"admissions_email": "admissions@nls.ac.in",
		"signature": "Admissions Office\nNLSIU",
		"pm_vidyalaxmi_url": "https://pmvidyalaxmi.co.in",
		"faq_url": "https://www.nls.ac.in/programme/ba-llb-hons/#admission",
		"financial_aid_policy_url": "https://www.nls.ac.in/information/students/financial-aid-for-students/",
		"max_upload_size_mb": 5,
		"allowed_file_types": "pdf, jpg, jpeg, png",
		"ews_certificate_max_age_days": 365,
		"obc_certificate_max_age_days": 365,
		"karnataka_min_years": 7,
		"pwd_min_benchmark": 40,
		"fee_reminder_days": "7, 3, 1",
		"xii_reminder_days_before": 15,
		"auto_send_mails": 1,
		"allow_edit_after_submit": 0,
		"notify_office_on_corrections": 1,
	}
	saved = {
		r[0]
		for r in frappe.db.sql("select field from `tabSingles` where doctype=%s", "CLAT Admission Settings")
	}
	for field, value in defaults.items():
		# only fields never saved: an office choice (even a cleared checkbox) is kept
		if field not in saved:
			settings.set(field, value)
			changed = True
	if settings.is_new() or changed:
		settings.flags.ignore_permissions = True
		settings.flags.ignore_mandatory = True
		settings.save()
