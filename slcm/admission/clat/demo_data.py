# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Demo CLAT candidates at every stage (development / demo sites only).

	bench --site <site> execute slcm.admission.clat.demo_data.create
	bench --site <site> execute slcm.admission.clat.demo_data.delete

Every candidate is taken through the real stage methods (form, uploads, interview, verification,
fee, reporting, student), so the records look like real ones. Mails are switched off while this
runs. Demo records are tagged by an application number starting with "DEMO-" (admit cards
27100xxxx, emails @example.com) and live in five demo rounds whose titles end with "(Demo)"
(BA LLB First / Second / Third List, LLM First / Second List): later lists are at earlier stages.
"""

import io

import frappe
from frappe.utils import add_days, add_to_date, now_datetime, today

from slcm.admission.clat import CANDIDATE, ROUND, verifier_team

TAG = "DEMO-"
DEMO = " (Demo)"
# Finance fee certificates 2027-28 (BA LLB and LLM have the same components; SC/ST: lower deposit)
UG_FEES = [
	("SC/ST", 13900, 318200, 132800, 18800, 20000, 20000),
	("OBC/BC/EWS/PwD", 13900, 318200, 132800, 23700, 20000, 20000),
	("General", 13900, 318200, 132800, 23700, 30000, 20000),
]
PG_FEES = [
	("SC/ST", 13900, 318200, 132800, 18800, 20000, 20000),
	("OBC/BC/EWS/PwD", 13900, 318200, 132800, 23700, 20000, 20000),
	("General", 13900, 318200, 132800, 23700, 30000, 20000),
]
# list -> days from today: (published, form deadline, verification from, verification to, fee opens)
LISTS = {"First": (-10, -9, -9, -7, -3), "Second": (-3, -1, -1, 2, 4), "Third": (0, 2, 2, 4, 7)}

# (name, gender, category, allotted, horizontal, rank, target stage, round)
PEOPLE = [  # (name, gender, category, allotted, horizontal, rank, target stage, programme, list)
	("Karan Mehta", "Male", "General", "General", "", 47, "Enrolled", "UG", "First"),
	("Ishita Bose", "Female", "General", "General", "W", 36, "Admission Confirmed", "UG", "First"),
	("Nikhil Joshi", "Male", "EWS", "EWS", "", 88, "Fee Paid", "UG", "First"),
	("Rahul Gupta", "Male", "General", "General", "", 58, "Fee Pending", "UG", "First"),
	("Meghana Shetty", "Female", "General", "General", "W", 40, "Provisionally Accepted", "UG", "First"),
	("Deepak Menon", "Male", "SC", "SC", "", 164, "Withdrawn", "UG", "First"),
	("Pooja Hegde", "Female", "SC", "SC", "W", 275, "Fee Pending", "UG", "Second"),
	("Divya Krishnan", "Female", "ST", "ST", "", 330, "Returned for Correction", "UG", "Second"),
	("Kavya Nair", "Female", "General", "EWS", "EWS-KA*", 95, "Interview Scheduled", "UG", "Second"),
	("Mohammed Faiz", "Male", "OBC", "OBC", "OBC-KA*", 140, "Form Submitted", "UG", "Second"),
	("Vikram Singh", "Male", "SC", "SC", "SC-KA", 160, "Form Sent", "UG", "Second"),
	("Aditi Sharma", "Female", "General", "General", "W", 331, "Allotted", "UG", "Third"),
	("Ananya Iyer", "Female", "General", "KA-Students", "GC-KA*", 268, "Form Sent", "UG", "Third"),
	("Arjun Patel", "Male", "General", "General", "PWD*", 410, "Form Submitted", "UG", "Third"),
	("Arvind Kumar", "Male", "General", "General", "", 15, "Fee Paid", "PG", "First"),
	("Fatima Sheikh", "Female", "General", "General", "W", 30, "Provisionally Accepted", "PG", "First"),
	("Lakshmi Prasad", "Female", "OBC", "OBC", "W", 22, "Interview Scheduled", "PG", "First"),
	("Siddharth Rao", "Male", "OBC", "OBC", "", 52, "Returned for Correction", "PG", "First"),
	("Rohan Verma", "Male", "OBC", "OBC", "", 97, "Allotted", "PG", "Second"),
	("Sneha Reddy", "Female", "General", "General", "W", 84, "Form Sent", "PG", "Second"),
	# a verifier's correction request waiting for the second check (CLAT Correction Reviewer)
	("Neha Kulkarni", "Female", "General", "General", "W", 120, "Correction Review", "UG", "Second"),
]
DEMO_REVIEWER = "clat.reviewer.demo@example.com"
ORDER = [
	"Allotted",
	"Form Sent",
	"Form Submitted",
	"Interview Scheduled",
	"Returned for Correction",
	"Provisionally Verified",
	"Provisionally Accepted",
	"Fee Pending",
	"Fee Paid",
	"Admission Confirmed",
	"Enrolled",
]
CITIES = [
	("Pune", "Maharashtra", "411001"),
	("Mysuru", "Karnataka", "570001"),
	("Chennai", "Tamil Nadu", "600001"),
	("Jaipur", "Rajasthan", "302001"),
	("Kochi", "Kerala", "682001"),
	("Lucknow", "Uttar Pradesh", "226001"),
]


def _pdf() -> bytes:
	from pypdf import PdfWriter

	w = PdfWriter()
	w.add_blank_page(width=200, height=200)
	buf = io.BytesIO()
	w.write(buf)
	return buf.getvalue()


def _form_values(i, gender, level):
	city, state, pin = CITIES[i % len(CITIES)]
	parent = "Father" if i % 2 else "Mother"
	v = {
		"gender": gender,
		"date_of_birth": f"{2000 + (i % 3) if level == 'PG' else 2007 - (i % 2)}-0{1 + i % 9}-1{i % 9}",
		"mobile": f"98{45000000 + i * 1311:08d}",
		"nationality": "Indian",
		"religion": "",
		"id_proof_type": "Aadhaar Card",
		"id_proof_number": f"{2345_6789_0000 + i * 7919}",
		"address": f"{10 + i}, {['MG Road', 'Park Street', 'Lake View', 'Temple Road'][i % 4]}, {city}",
		"city": city,
		"state": state,
		"pincode": pin,
		"is_bengaluru_resident": "No",
		"hostel_required": "Yes" if i % 3 else "No",
		f"{parent.lower()}_name": f"{['Suresh', 'Lakshmi', 'Ramesh', 'Geetha'][i % 4]} {['Kumar', 'Devi', 'Rao', 'Nair'][i % 4]}",
		f"{parent.lower()}_mobile": f"97{41000000 + i * 977:08d}",
		"class_x_board": "CBSE",
		"class_x_year": 2017 if level == "PG" else 2023,
		"class_x_percentage": 88 + i % 10,
		"class_xii_status": "Passed",
		"class_xii_board": "CBSE",
		"class_xii_year": 2019 if level == "PG" else 2025,
		"class_xii_percentage": 85 + i % 12,
		"decl_information_accurate": 1,
		"decl_share_information": 1,
		"decl_receive_communications": 1,
		"decl_withdrawal_conditions": 1,
	}
	if level == "PG":
		v.update(
			{
				"llb_degree": "Integrated LL.B. (5-year, e.g. B.A., LL.B.)",
				"llb_college": "Government Law College",
				"llb_university": "State Law University",
				"llb_city": city,
				"llb_year": 2025,
				"llb_percentage": 64 + i % 15,
				"llb_certificate_type": "Degree Certificate" if i % 2 else "Provisional Degree Certificate",
				"concentration_preference_1": "Public Law",
				"concentration_preference_2": "Law and Technology",
				"concentration_preference_3": "Commercial Law",
				"concentration_preference_4": "Criminal Law",
			}
		)
	return v


def _upload_all(doc, pdf):
	"""Attach a (blank) PDF to every document row the candidate has to upload."""
	for row in doc.documents:
		if row.file:
			continue
		f = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{doc.admit_card_number}_{frappe.scrub(row.document_type)[:40]}.pdf",
				"is_private": 1,
				"content": pdf,
				"attached_to_doctype": CANDIDATE,
				"attached_to_name": doc.name,
			}
		).insert(ignore_permissions=True)  # demo setup
		row.file = f.file_url
		row.uploaded_on = now_datetime()


def _demo_programme(level: str) -> str:
	"""The CLAT Programme of a level (the defaults make BA LLB and LLM), with a fee structure."""
	from slcm.admission.clat import default_programme
	from slcm.admission.clat.defaults import apply_programme_defaults

	apply_programme_defaults()
	name = default_programme(level)
	if not name:
		frappe.throw(f"No {level} CLAT Programme for the demo data.")
	programme = frappe.get_doc("CLAT Programme", name)
	if programme.fee_structure:
		return name
	programme.set(
		"fee_structure",
		[
			{
				"fee_category": c,
				"admission_fee": a,
				"tuition_fee": t,
				"housing_fee": h,
				"refundable_deposit": d,
				"counselling_registration_fee": cr,
				"confirmation_fee": cf,
			}
			for c, a, t, h, d, cr, cf in (UG_FEES if level == "UG" else PG_FEES)
		],
	)
	programme.save(ignore_permissions=True)  # demo setup
	settings = frappe.get_single("CLAT Admission Settings")
	if not settings.payment_gateway:
		settings.payment_gateway = "Razorpay"
		settings.save(ignore_permissions=True)  # demo setup
	return name


def _demo_round(level: str, listname: str) -> str:
	"""The demo round of a programme and allotment list (made once, with schedule; fees on the programme)."""
	prog = _demo_programme(level)
	title = f"CLAT 2027 - {prog} - {listname} List{DEMO}"
	if frappe.db.exists(ROUND, title):
		return title
	pub, form_end, ver_from, ver_to, fee_open = LISTS[listname]
	day = lambda n, hm="14:00:00": f"{add_days(today(), n)} {hm}"  # noqa: E731
	doc = frappe.get_doc(
		{
			"doctype": ROUND,
			"round_title": title,
			"clat_year": 2027,
			"allotment_list": listname,
			"clat_programme": prog,
			"programme": "BALLB" if level == "UG" else "DEMO-LLM",
			"academic_year": "AY 2027 - 2028",
			"status": "Active",
			"list_published_on": day(pub),
			"form_deadline": day(form_end),
			"verification_from": add_days(today(), ver_from),
			"verification_to": add_days(today(), ver_to),
			"verification_closes_on": day(ver_to + 1, "17:00:00"),
			"confirmation_fee_deadline": day(fee_open - 1, "13:00:00"),
			"fee_opens_on": add_days(today(), fee_open),
			"fee_deadline": day(fee_open + 30, "17:00:00"),
			"reporting_date": "2027-06-28",
			"reporting_venue": "NLSIU Campus, Bengaluru",
			"orientation_date": "2027-06-30",
			"class_xii_deadline": "2027-09-30",
			"interview_verifier_team": [{"user": u} for u in _team(level)],
			"interview_slots": [
				{
					"slot_date": add_days(today(), max(ver_from, 1) + k),
					"from_time": f"{11 + 3 * j}:00:00",
					"to_time": f"{12 + 3 * j}:00:00",
					"capacity": 5,
					"meeting_link": f"https://zoom.us/j/9{abs(hash(title)) % 10**8:08d}{k}{j}",
					"meeting_id": f"9{k}{j} 000 {abs(hash(title)) % 10**4:04d}",
					"passcode": f"nls{k}{j}",
				}
				for k in range(2)
				for j in range(2)
			],
		}
	).insert(ignore_permissions=True)  # demo setup
	return doc.name


def _team(level):
	"""The demo verifiers of a programme: from a round of that level with an Interview Verifiers team."""
	for r in frappe.get_all("CLAT Admission Round", filters={"programme_level": level}, pluck="name"):
		team = verifier_team(r)
		if team:
			return team
	return []


def _demo_reviewer():
	"""A demo CLAT Correction Reviewer: the second check is never done by the person who asked."""
	if not frappe.db.exists("User", DEMO_REVIEWER):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": DEMO_REVIEWER,
				"first_name": "Demo Reviewer",
				"send_welcome_email": 0,
				"roles": [{"role": "CLAT Correction Reviewer"}],
			}
		).insert(ignore_permissions=True)  # demo setup
	return DEMO_REVIEWER


def create():
	frappe.only_for("System Manager")
	settings = frappe.get_single("CLAT Admission Settings")
	auto = settings.auto_send_mails
	frappe.db.set_single_value("CLAT Admission Settings", "auto_send_mails", 0)  # no mails for demo data
	pdf = _pdf()
	made = []
	try:
		for i, (name, gender, cat, allotted, horiz, rank, stage, lvl, listname) in enumerate(PEOPLE, start=1):
			admit = f"27100{i:04d}"
			round_name = _demo_round(lvl, listname)
			if frappe.db.exists(CANDIDATE, {"admit_card_number": admit, "admission_round": round_name}):
				continue
			doc = frappe.get_doc(
				{
					"doctype": CANDIDATE,
					"admission_round": round_name,
					"programme_level": lvl,
					"admit_card_number": admit,
					"application_number": f"{TAG}{admit}",
					"candidate_name": name,
					"email": f"{frappe.scrub(name).replace('_', '.')}.demo@example.com",
					"mobile": f"98{45000000 + i * 1311:08d}",
					"gender": gender,
					"clat_rank": rank,
					"category": cat,
					"allotted_category": allotted,
					"horizontal_category": horiz,
					"counselling_fee_paid": 30000 if cat == "General" else 20000,
					"confirmation_fee_paid": 1,
				}
			).insert(ignore_permissions=True)  # demo setup
			# Correction Review: asked like Returned for Correction, but not reviewed yet
			step = "Returned for Correction" if stage == "Correction Review" else stage
			target = ORDER.index(step) if step in ORDER else ORDER.index("Form Sent")
			team = _team(lvl)
			if target >= 1:
				doc.send_form(send_mail=0)
			if target >= 2:
				doc.reload()
				doc.update(_form_values(i, gender, lvl))
				if doc.is_karnataka_student:
					doc.set(
						"schooling",
						[
							{
								"institution_name": "Kendriya Vidyalaya",
								"city": "Bengaluru",
								"year_of_joining": 2012,
								"year_of_leaving": 2025,
							}
						],
					)
				doc.save_as_system()
				doc.reload()
				_upload_all(doc, pdf)
				doc.save_as_system()
				doc.submit_form()
			if target >= 3:
				doc.reload()
				doc.schedule_interview(
					add_days(today(), 1 + i % 3),
					meeting_link=f"https://zoom.us/j/{9000000000 + i}?pwd=Demo{i}",
					meeting_id=f"900 000 {i:04d}",
					meeting_passcode=f"demo{i}",
					verifier=[team[i % len(team)]] if team else None,
					send_mail=0,
					interview_start_time=f"{10 + i % 6:02d}:00",
					interview_end_time=f"{10 + i % 6:02d}:30",
				)
			if step == "Returned for Correction":
				doc.reload()
				row = next(
					d for d in doc.documents if d.file and d.is_mandatory and "Photo ID" in d.document_type
				)
				row.verification_status = "Not Verified"
				row.remarks = "The scan is blurred: upload a clear copy of the original."
				doc.save_as_system()
				# asked by the candidate's verifier, so the office (and the demo reviewer) can do the check
				me = frappe.session.user
				# demo setup (System Manager only): act as the verifier / a separate reviewer, then switch back
				frappe.set_user(doc.verifier or me)  # nosemgrep
				try:
					frappe.get_doc(CANDIDATE, doc.name).record_verification(
						"Returned for Correction",
						deficiency_details=f"- {row.document_type}: {row.remarks}",
						send_mail=0,
						correction_deadline=add_to_date(now_datetime(), days=2),
					)
				finally:
					frappe.set_user(me)  # nosemgrep
				if stage == "Returned for Correction":  # the second check approves it
					me = frappe.session.user
					# demo setup (System Manager only): act as the verifier / a separate reviewer, then switch back
					frappe.set_user(_demo_reviewer())  # nosemgrep
					try:
						rev = frappe.get_doc(CANDIDATE, doc.name)
						rev.review_corrections(
							[{"row": r.name, "decision": "Approved"} for r in rev.rows_for_correction()],
							send_mail=0,
						)
					finally:
						frappe.set_user(me)  # nosemgrep
			elif target >= 5:
				doc.reload()
				doc.record_verification("Verified", remarks="All documents in order.", send_mail=0)
			if target >= 6:
				doc.reload()
				doc.mark_provisionally_accepted()
			if target >= 7:
				doc.reload()
				doc.send_fee_link(send_mail=0)
			if target >= 8:
				doc.reload()
				doc.action_record_offline_payment(doc.net_fee_payable, f"NEFT{admit}", send_mail=0)
			if target >= 9:
				doc.reload()
				mandatory = [d.name for d in doc.documents if d.file and d.is_mandatory]
				doc.mark_reported(1, 1, "Originals verified.", mandatory, "Suresh Kumar", "Father")
			if target >= 10:
				doc.reload()
				if doc.status == "Admission Confirmed":
					doc.create_student()
			if stage == "Withdrawn":
				doc.reload()
				doc.close("Withdrawn", "Chose Exit at the Consortium counselling.", send_mail=0)
			made.append((doc.name, name, frappe.db.get_value(CANDIDATE, doc.name, "status")))
		frappe.db.commit()
	except Exception:
		frappe.db.rollback()  # nothing half-made is kept
		raise
	finally:
		frappe.db.set_single_value("CLAT Admission Settings", "auto_send_mails", auto)
		frappe.db.commit()
	for row in made:
		print(*row, sep=" | ")
	return made


def delete():
	"""Remove the demo candidates (and the demo students / files / payment records they made)."""
	frappe.only_for("System Manager")
	names = frappe.get_all(CANDIDATE, {"application_number": ["like", f"{TAG}%"]}, pluck="name")
	for sm in frappe.get_all("Student Master", {"application_number": ["in", names or [""]]}, pluck="name"):
		frappe.delete_doc("Student Master", sm, force=1, ignore_permissions=True)
	for name in names:
		frappe.db.delete("ToDo", {"reference_type": CANDIDATE, "reference_name": name})
		# candidate first: its document files are protected while it exists (clat/documents.py)
		frappe.delete_doc(CANDIDATE, name, force=1, ignore_permissions=True)
		for f in frappe.get_all(
			"File", {"attached_to_doctype": CANDIDATE, "attached_to_name": name}, pluck="name"
		):
			frappe.delete_doc("File", f, force=1, ignore_permissions=True)
	rounds = frappe.get_all(ROUND, {"round_title": ["like", f"%{DEMO}"]}, pluck="name")
	for r in rounds:
		if not frappe.db.exists(CANDIDATE, {"admission_round": r}):
			frappe.delete_doc(ROUND, r, force=1, ignore_permissions=True)
	frappe.db.commit()
	print(f"deleted {len(names)} demo candidates and {len(rounds)} demo rounds")
