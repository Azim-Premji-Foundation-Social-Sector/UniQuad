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
	("Passport-size colour photograph", "Both", "Always", 1, "Recent, front-facing."),
	("Class X Marksheet", "Both", "Always", 1, "DigiLocker copy accepted for counselling."),
	(
		"Class XII Marksheet",
		"Both",
		"Class XII Passed",
		1,
		"Candidates who took Class XII in the previous year or earlier must upload the marksheet. DigiLocker copy accepted.",
	),
	(
		"Class XII Declaration (Annexure-I)",
		"UG",
		"Class XII Appearing",
		1,
		"Only if you have not yet taken Class XII or not received the marksheet. Admission stays provisional until the "
		"marksheet is submitted by the Class XII deadline.",
	),
	(
		"LLB Degree Certificate and Marksheet",
		"PG",
		"LLB Completed",
		1,
		"Provisional degree certificate is accepted.",
	),
	("LLB Undertaking", "PG", "LLB Awaiting Result", 1, "Only if the LLB result is awaited."),
	(
		"Caste Certificate (SC / ST / OBC-NCL)",
		"Both",
		"Category SC/ST/OBC",
		1,
		AUTHORITIES
		+ " OBC certificate must state Non-Creamy Layer and be valid; where no validity is stated, "
		"it must not be older than one year as on the reference date.",
	),
	(
		"EWS Certificate",
		"Both",
		"EWS",
		1,
		AUTHORITIES + " Must not be older than one year as on the reference date.",
	),
	(
		"Disability Certificate / UDID Card",
		"Both",
		"PwD",
		1,
		"Must state benchmark disability of 40% or more. Issued by a Medical Board, CMO, Medical Superintendent, Civil "
		"Surgeon or Director of a government hospital, or another authority designated by the State/UT.",
	),
	(
		"Karnataka Study Certificate",
		"Both",
		"Karnataka Student",
		1,
		"From duly recognised and affiliated schools/colleges, showing at least seven years of study in Karnataka. "
		"A domicile certificate is not accepted.",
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


def with_buttons(html: str) -> str:
	for old, new in LINK_UPGRADES:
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


FORM_COMMON_TOP = """
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Congratulations on being provisionally selected to the {{ programme_name }} programme at the {{ settings.university_name }} ({{ settings.university_short_name }}), Bengaluru.</p>
<p>We are delighted to welcome you to the {{ settings.university_short_name }} community and look forward to your contributions to the intellectual and cultural life of our University. At {{ settings.university_short_name }}, you will become part of a vibrant and lifelong network of scholars, alumni, and students who are making a meaningful impact in India and around the world.</p>
<p>You are requested to fill up the <b>{{ settings.university_short_name }} Application Form</b> using your personal link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>
<p>Please refer to the attached admission notification, which sets out the steps for the online document verification process and the documents you have to upload while filling up this form. We request you to upload the documents by <b>{{ fmt_datetime(round.form_deadline) }}</b>. In case of any difficulty in submission of documents, you can email {{ settings.admissions_email }}.</p>
{% if fee_details_url %}<p>The details of the fees of the programme can be found <a href="{{ fee_details_url }}">here</a>.</p>{% endif %}
{% if settings.financial_aid_policy_url %}<p>Those interested in financial aid may refer to the <a href="{{ settings.financial_aid_policy_url }}">Financial Aid Policy</a>.{% if settings.financial_aid_form_url %} Candidates may apply for financial aid through <a href="{{ settings.financial_aid_form_url }}">this application form</a>. Please use the same email address that is registered with CLAT {{ round.clat_year }}.{% endif %}</p>{% endif %}
<p>You will receive a separate email with your scheduled interview slot for the online document verification, along with a Microsoft Teams meeting link. Please join the meeting at the designated time with the original copies of all documents submitted on the portal ready for verification. While the verification itself may take no more than five minutes, you may need to remain available online for the entire duration of the assigned time slot.</p>
"""
FORM_COMMON_BOTTOM = (
	"""
{% if settings.faq_url %}<p>For questions on counselling and the online verification process, you may refer to the <a href="{{ settings.faq_url }}">FAQ page</a>.</p>{% endif %}
<p>We look forward to welcoming you to the University.</p>
"""
	+ SIGN
)

ACCOMMODATION_UG = """<p>All outstation candidates selected for the B.A., LL.B. (Hons.) Programme shall be provided residential accommodation. Candidates whose CLAT {{ round.clat_year }} Admit Card shows a Bengaluru address will be treated as Bengaluru residents, and they will not be given residential accommodation.</p>"""
ACCOMMODATION_PG = """<p>Outstation students admitted into the LL.M. programme shall be provided with off-campus accommodation only if accommodation is available. The process of application for accommodation shall be notified later after the completion of the first round of counselling. Candidates whose CLAT {{ round.clat_year }} Admit Card shows a Bengaluru address will be treated as Bengaluru residents, and they will not be given any residential accommodation. Accommodation may be provided to students who have benchmark locomotive disabilities.</p>"""


def _acceptance(qualifying):
	return (
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is to inform you that you have been <b>provisionally accepted</b> for admission to the {{ programme_name }} Programme at {{ settings.university_name }} in furtherance of the CLAT {{ round.clat_year }} Admissions Counselling Process after provisional verification of documents through an online process.</p>
{% if round.confirmation_fee_deadline %}<p>You are directed to pay the confirmation fee on the CLAT Consortium of NLUs Portal within the deadline stipulated by the Consortium: <b>{{ fmt_datetime(round.confirmation_fee_deadline) }}</b>.</p>{% endif %}
<p>The payment of the University Fee shall be enabled{% if round.fee_opens_on %} by {{ fmt_date(round.fee_opens_on) }}{% endif %}. A separate email shall be sent to you with the link for payment of fees. You are required to pay the fees within the deadline stipulated in the {{ settings.university_short_name }} Admission Notification{% if round.fee_deadline %}: <b>{{ fmt_datetime(round.fee_deadline) }}</b>{% endif %}.</p>
<p>This admission is provisional and is subject to:</p>
<ol>
<li>Payment of the Confirmation Fee to the CLAT Consortium of NLUs{% if round.confirmation_fee_deadline %} by {{ fmt_datetime(round.confirmation_fee_deadline) }}{% endif %};</li>
<li>Payment of full fees to the University{% if round.fee_deadline %} by {{ fmt_datetime(round.fee_deadline) }}{% endif %};</li>
<li>Verification of original documents during admission registration and onboarding; and</li>
<li>Attainment of the stipulated minimum percentage of marks in the qualifying examination ["""
		+ qualifying
		+ """].</li>
</ol>
<p>In the event of any discrepancy in the documents or information provided by you, {{ settings.university_short_name }} reserves the right to cancel this provisional admission and take appropriate action.</p>
"""
		+ SIGN
	)


def _fee(qualifying):
	return (
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Congratulations!</p>
<p>As communicated to you, you have been provisionally accepted for admission to the {{ programme_name }} Programme at {{ settings.university_name }} in furtherance of the CLAT {{ round.clat_year }} Admissions Counselling Process after provisional verification of documents through an online process.</p>
<p>Pursuant to the {{ settings.university_short_name }} Admission Notification and the instructions issued by the CLAT Consortium of NLUs, you are required to pay the University Fee before <b>{{ fmt_datetime(round.fee_deadline) }}</b> through this payment link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>
<table cellpadding="6" style="border-collapse:collapse;border:1px solid #ddd">
<tr><td>Total Fee</td><td align="right">{{ fmt_money(doc.total_fee) }}</td></tr>
<tr><td>Less: Counselling Registration Fee</td><td align="right">{{ fmt_money(doc.less_counselling_fee) }}</td></tr>
<tr><td>Less: Confirmation Fee</td><td align="right">{{ fmt_money(doc.less_confirmation_fee) }}</td></tr>
<tr><td><b>Net Fee Payable to the University</b></td><td align="right"><b>{{ fmt_money(doc.net_fee_payable) }}</b></td></tr>
</table>
<p>All candidates who select the <b>Freeze</b> option during the counselling process must pay the University Fee on or before {{ fmt_datetime(round.fee_deadline) }}, regardless of whether they have applied for financial aid or not. Failure to pay the fees by the due date will result in the cancellation of provisional admission.</p>
<p><b>Financial aid:</b> candidates must first apply under the PM Vidyalaxmi Scheme{% if settings.pm_vidyalaxmi_url %} (<a href="{{ settings.pm_vidyalaxmi_url }}">{{ settings.pm_vidyalaxmi_url }}</a>){% endif %}{% if settings.financial_aid_form_url %}, and then apply for University financial aid through <a href="{{ settings.financial_aid_form_url }}">this form</a>{% endif %}{% if round.fa_deadline %} by {{ fmt_datetime(round.fa_deadline) }}{% endif %}. Since the fee deadline falls before the financial aid decision, please pay the full fee; aided students are reimbursed up to the extent of the aid.</p>
<p>It is reiterated that your admission is provisional and is subject to payment of fees to the University by {{ fmt_datetime(round.fee_deadline) }}, verification of original documents during admission registration and onboarding, and attainment of the stipulated minimum percentage of marks in the qualifying examination ["""
		+ qualifying
		+ """].</p>
<p>In case of any discrepancy in documents or any other information provided by you, {{ settings.university_short_name }} reserves the right to cancel the admission and take appropriate action.</p>
"""
		+ SIGN
	)


TEMPLATES = {
	"tpl_form_ug": (
		"CLAT - Admission Form (BA LLB)",
		"CLAT {{ round.clat_year }}: Provisional Allotment to B.A., LL.B. (Hons.) Programme at {{ settings.university_short_name }}",
		FORM_COMMON_TOP + ACCOMMODATION_UG + FORM_COMMON_BOTTOM,
	),
	"tpl_form_pg": (
		"CLAT - Admission Form (LLM)",
		"CLAT {{ round.clat_year }}: Provisional Allotment to LL.M. Programme at {{ settings.university_short_name }}",
		FORM_COMMON_TOP + ACCOMMODATION_PG + FORM_COMMON_BOTTOM,
	),
	"tpl_interview": (
		"CLAT - Interview Schedule",
		"CLAT {{ round.clat_year }}: Online Document Verification Interview - {{ fmt_date(doc.interview_date) }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is with reference to your provisional selection to {{ settings.university_name }} ({{ settings.university_short_name }}) against the {{ round.allotment_list }} Allotment List of CLAT {{ round.clat_year }} published by the CLAT Consortium of NLUs.</p>
<p>In furtherance of the Admission Notification published on the {{ settings.university_short_name }} website, you are hereby informed that your interview on Microsoft Teams is scheduled for <b>{{ fmt_date(doc.interview_date) }}</b>.</p>
<p>Please find below the Teams meeting details:</p>
<p>Meeting link: {% if doc.meeting_link %}<a href="{{ doc.meeting_link }}">Join the meeting</a>{% else %}will be shared separately{% endif %}<br>
Meeting ID: {{ doc.meeting_id or '-' }}<br>
Passcode: {{ doc.meeting_passcode or '-' }}<br>
Time Slot: <b>{{ doc.interview_time }}</b></p>
<p>You are required to join the Teams meeting room at the notified slot and wait in the waiting room. Though each interview may not take longer than 5 minutes, you may be required to be online for the duration of the slot notified. Please keep the originals of all uploaded documents with you.</p>
<p>If you have not yet completed the Application Form and document upload, please do so before the interview using your link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>
"""
		+ SIGN,
	),
	"tpl_deficiency": (
		"CLAT - Document Deficiency",
		"CLAT {{ round.clat_year }}: Documents required for your admission verification",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>During the online verification of your documents for admission to the {{ programme_name }} Programme, the following deficiency was noted:</p>
<blockquote style="border-left:3px solid #920C24;padding-left:10px">{{ (doc.deficiency_details or '') | e | replace('\\n', '<br>') }}</blockquote>
<p>Please upload the correct documents using your link at the earliest: <a href="{{ portal_link }}">{{ portal_link }}</a>. Your provisional admission can be accepted only after the documents are in order.</p>
<p>For any difficulty, please write to {{ settings.admissions_email }}.</p>
"""
		+ SIGN,
	),
	"tpl_acceptance_ug": (
		"CLAT - Provisional Acceptance (BA LLB)",
		"Provisional Verification of Documents for Admission into the B.A., LL.B. (Hons.) Programme",
		_acceptance("Class XII or equivalent examination"),
	),
	"tpl_acceptance_pg": (
		"CLAT - Provisional Acceptance (LLM)",
		"Provisional Verification of Documents for Admission into the LL.M. Programme",
		_acceptance("LLB or equivalent examination"),
	),
	"tpl_fee_ug": (
		"CLAT - University Fee Payment (BA LLB)",
		"CLAT {{ round.clat_year }}: Payment of University Fee - B.A., LL.B. (Hons.)",
		_fee("Class XII or equivalent examination"),
	),
	"tpl_fee_pg": (
		"CLAT - University Fee Payment (LLM)",
		"CLAT {{ round.clat_year }}: Payment of University Fee - LL.M.",
		_fee("LLB or equivalent examination"),
	),
	"tpl_fee_reminder": (
		"CLAT - Fee Payment Reminder",
		"Reminder: University Fee due by {{ fmt_datetime(round.fee_deadline) }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is a reminder that the University Fee of <b>{{ fmt_money(doc.net_fee_payable) }}</b> for your provisional admission to the {{ programme_name }} Programme is due by <b>{{ fmt_datetime(round.fee_deadline) }}</b>{% if days_left is defined %} ({{ days_left }} day(s) left){% endif %}.</p>
<p>Pay through your link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>
<p>Failure to pay by the due date will result in the cancellation of provisional admission. Please ignore this mail if you have already paid.</p>
"""
		+ SIGN,
	),
	"tpl_fee_received": (
		"CLAT - Fee Received",
		"CLAT {{ round.clat_year }}: University Fee received",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>We have received your University Fee of <b>{{ fmt_money(doc.fee_paid_amount) }}</b> (reference {{ doc.payment_reference }}) towards the {{ programme_name }} Programme.</p>
<p>Your admission remains provisional until your original documents are verified on campus{% if round.reporting_date %} on the Reporting Day, <b>{{ fmt_date(round.reporting_date) }}</b>{% endif %}. Details of the reporting will be sent to you separately.</p>
"""
		+ SIGN,
	),
	"tpl_cancellation": (
		"CLAT - Admission Cancelled",
		"CLAT {{ round.clat_year }}: Your provisional admission to {{ settings.university_short_name }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>This is to inform you that your provisional admission to the {{ programme_name }} Programme at {{ settings.university_name }} under CLAT {{ round.clat_year }} stands <b>{{ doc.status | lower }}</b>.</p>
{% if doc.cancellation_reason %}<p>Reason: {{ doc.cancellation_reason | e }}</p>{% endif %}
<p>For any query, please write to {{ settings.admissions_email }}.</p>
"""
		+ SIGN,
	),
	"tpl_reporting": (
		"CLAT - Reporting Day",
		"CLAT {{ round.clat_year }}: Reporting for admission registration on {{ fmt_date(round.reporting_date) }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Welcome to {{ settings.university_short_name }}! You are required to report at <b>{{ round.reporting_venue or settings.university_name }}</b> on <b>{{ fmt_date(round.reporting_date) }}</b> with at least one parent for the verification of original documents and completion of admission-related processes. Your admission becomes final only after this verification.</p>
<p>Please bring the originals of every document you uploaded, along with one set of self-attested copies.</p>
{% if doc.programme_level != 'PG' and doc.accommodation_eligible %}<p>Residential accommodation will be provided to you on campus.</p>{% elif doc.is_bengaluru_resident == 'Yes' %}<p>As your CLAT Admit Card shows a Bengaluru address, you are treated as a Bengaluru resident and will not be given residential accommodation.</p>{% endif %}
{% if round.orientation_date %}<p>Orientation begins on {{ fmt_date(round.orientation_date) }}. The detailed schedule will be notified separately.</p>{% endif %}
"""
		+ SIGN,
	),
	"tpl_form_received": (
		"CLAT - Form Received",
		"CLAT {{ round.clat_year }}: Application form received",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>We have received your {{ settings.university_short_name }} Application Form and documents for the {{ programme_name }} Programme{% if doc.form_submitted_on %} on <b>{{ fmt_datetime(doc.form_submitted_on) }}</b>{% endif %}.</p>
<p>Your documents will now be verified. You will receive your online verification interview slot and the Microsoft Teams meeting details by email. Please keep the originals of all uploaded documents ready for the interview.</p>
"""
		+ button("View Your Application")
		+ SIGN,
	),
	"tpl_corrections_received": (
		"CLAT - Corrections Received",
		"CLAT {{ round.clat_year }}: Corrected documents received",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>Thank you. We have received your corrected documents for the {{ programme_name }} Programme:</p>
{% if corrected_documents %}<ul>{% for d in corrected_documents %}<li>{{ d | e }}</li>{% endfor %}</ul>{% endif %}
<p>The Admissions Office will verify them and write to you. You do not need to do anything else for now.</p>
"""
		+ button("View Your Application")
		+ SIGN,
	),
	"tpl_xii_reminder": (
		"CLAT - Class XII Marksheet Reminder",
		"Reminder: submit your Class XII marksheet by {{ fmt_date(round.class_xii_deadline) }}",
		"""
<p>Dear {{ doc.candidate_name | e }},</p>
<p>You were admitted on the basis of the Annexure-I declaration. As per your undertaking, you must submit your Class XII marksheet and certificate showing that you meet the eligibility criteria by <b>{{ fmt_date(round.class_xii_deadline) }}</b>.</p>
<p>Upload it through your link: <a href="{{ portal_link }}">{{ portal_link }}</a></p>
<p>A candidate who fails to meet the criteria or to submit by the deadline withdraws from the programme and forfeits the fees paid.</p>
"""
		+ SIGN,
	),
}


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
				}
			).insert(ignore_permissions=True)  # setup: runs from a patch
		if not settings.get(field):
			settings.set(field, name)
			changed = True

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
	if not settings.verifier_checklist:
		settings.verifier_checklist = VERIFIER_CHECKLIST.strip()
		changed = True

	defaults = {
		"university_name": "National Law School of India University",
		"university_short_name": "NLSIU",
		"admissions_email": "admissions@nls.ac.in",
		"signature": "Admissions Office\nNLSIU",
		"pm_vidyalaxmi_url": "https://pmvidyalaxmi.co.in",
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
