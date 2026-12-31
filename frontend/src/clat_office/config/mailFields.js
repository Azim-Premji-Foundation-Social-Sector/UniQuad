// Mail Templates editor → "Insert field": what the office can put in a mail, in plain words.
// Each `code` is filled in per candidate when the mail is sent (slcm/admission/clat/mailer.py build_context).
const BUTTON = (label) =>
	`<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:18px 0 6px"><tr><td align="center" bgcolor="#920C24" style="border-radius:6px;background:#920C24"><a href="{{ portal_link }}" target="_blank" style="display:inline-block;padding:12px 26px;font-family:Arial,Helvetica,sans-serif;font-size:15px;font-weight:bold;color:#ffffff;text-decoration:none;border-radius:6px">${label}</a></td></tr></table>`;

export const MAIL_FIELDS = [
	{ group: "Candidate", items: [
		["Candidate name", "{{ doc.candidate_name | e }}"],
		["CLAT Admit Card number", "{{ doc.admit_card_number }}"],
		["CLAT rank", "{{ doc.clat_rank }}"],
		["Programme name (set on the candidate's programme)", "{{ programme_name }}"],
	] },
	{ group: "Round and dates", items: [
		["CLAT year", "{{ round.clat_year }}"],
		["Allotment list (First, Second…)", "{{ round.allotment_list }}"],
		["Form deadline (1400 hours on …)", "{{ fmt_on(round.form_deadline) }}"],
		["Verification closes", "{{ fmt_on(round.verification_closes_on) }}"],
		["Consortium fee deadline", "{{ fmt_on(round.confirmation_fee_deadline) }}"],
		["University Fee deadline", "{{ fmt_datetime_ampm(round.fee_deadline) }}"],
		["Reporting Day", "{{ fmt_date(round.reporting_date) }}"],
		["Class XII deadline", "{{ fmt_date(round.class_xii_deadline) }}"],
	] },
	{ group: "Interview", items: [
		["Interview date", "{{ fmt_date(doc.interview_date) }}"],
		["Interview time", "{{ doc.interview_time }}"],
		["Meeting link", "{{ doc.meeting_link }}"],
		["Meeting ID", "{{ doc.meeting_id }}"],
		["Passcode", "{{ doc.meeting_passcode }}"],
	] },
	{ group: "Corrections and fee", items: [
		["What to correct (the office's message)", "{{ doc.deficiency_details | e }}"],
		["Correction deadline", "{{ fmt_on(doc.correction_deadline) }}"],
		["Net Fee Payable", "{{ fmt_money(doc.net_fee_payable) }}"],
		["Amount paid", "{{ fmt_money(doc.fee_paid_amount) }}"],
		["Receipt number", "{{ doc.receipt_number }}"],
	] },
	{ group: "Change request (locked field)", items: [
		["Field asked about", "{{ change_request.field_label | e }}"],
		["Value now", "{{ change_request.current_value | e }}"],
		["Candidate's reason", "{{ change_request.reason | e }}"],
		["Decision (Approved / Rejected)", "{{ change_request.status }}"],
		["Note from the office", "{{ change_request.decision_note | e }}"],
		["Change Requests page (office mail)", "{{ office_link }}"],
	] },
	{ group: "University and links", items: [
		["University name", "{{ settings.university_name }}"],
		["University short name (NLSIU)", "{{ settings.university_short_name }}"],
		["Admissions email", "{{ settings.admissions_email }}"],
		["Portal link (address)", "{{ portal_link }}"],
		["Portal button: Log in to the Admission Portal", BUTTON("Log in to the Admission Portal")],
	] },
];
