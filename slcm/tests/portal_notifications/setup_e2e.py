"""Test users and notifications for the portal notifications browser tests (ui/).

	bench --site <dev site> execute slcm.tests.portal_notifications.setup_e2e.run
	bench --site <dev site> execute slcm.tests.portal_notifications.setup_e2e.seed_one --kwargs "{'portal': 'parent', 'title': 'Hello'}"

Developer-mode sites only: it creates three portal users with a known password and links them
to an existing student and faculty record. Never run it on a live site.
"""

import json

import frappe
from frappe.utils.password import update_password

PASSWORD = "E2e-Notify-2026!"
USERS = {
	"parent": ("e2e-nt-parent@example.com", "slcm_parent"),
	"student": ("e2e-nt-student@example.com", "slcm_Student"),
	"faculty": ("e2e-nt-faculty@example.com", "slcm_Faculty"),
}


def _guard():
	if not frappe.conf.developer_mode:
		frappe.throw("setup_e2e only runs on a developer-mode site.")


def run():
	from slcm.notifications.service import notify

	_guard()
	for email, role in USERS.values():
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": "E2E",
					"last_name": role,
					"user_type": "Website User",
					"send_welcome_email": 0,
				}
			).insert(ignore_permissions=True)
		frappe.get_doc("User", email).add_roles(role)
		update_password(email, PASSWORD)

	parent, student, faculty = USERS["parent"][0], USERS["student"][0], USERS["faculty"][0]
	ward = frappe.db.get_value("Student Master", {"user": student}, "name") or frappe.db.get_value(
		"Student Master", {"user": ["is", "not set"], "student_status": "Active"}, "name"
	)
	frappe.db.set_value("Student Master", ward, {"user": student, "student_status": "Active"})
	if not frappe.db.exists("Student Parent", {"parent": ward, "email": parent}):
		frappe.get_doc(
			{
				"doctype": "Student Parent",
				"parent": ward,
				"parenttype": "Student Master",
				"parentfield": "parents",
				"email": parent,
				"first_name": "E2E",
				"relation": "Guardian",
				"idx": 99,
			}
		).db_insert()
	fac = frappe.db.get_value("Faculty", {"user_id": faculty}, "name") or frappe.db.get_value(
		"Faculty", {"user_id": ["is", "not set"], "status": "Active"}, "name"
	)
	frappe.db.set_value("Faculty", fac, {"user_id": faculty, "status": "Active"})

	users = [parent, student, faculty]
	frappe.db.delete("Notification Log", {"for_user": ["in", users]})
	frappe.db.delete("Portal Push Subscription", {"user": ["in", users]})
	seeds = {
		"parent": [
			(
				"Student Absent",
				"E2E ward was marked absent",
				"Contract Law II · today",
				"attendance",
				{"ward": ward},
			),
			(
				"Payment Confirmation",
				"Payment received: ₹ 62,500.00",
				"Tuition · Receipt E2E-1",
				"fees",
				{"ward": ward},
			),
			("Announcement", "Parent-teacher meeting on Saturday", "10:00 AM · Main Auditorium", "", None),
		],
		"faculty": [
			(
				"Approval Request",
				"Condonation request from E2E Student",
				"Contract Law II",
				"attendance",
				{"tab": "condonation"},
			),
			(
				"Announcement",
				"Grade submission closes Friday",
				"Submit end-term grades",
				"communication",
				None,
			),
		],
		"student": [
			("Timetable Change", "Room changed for Jurisprudence", "Seminar Hall 2", "timetable", None),
			("Fee Reminder", "Fee due on 10 Dec", "₹ 62,500.00 · Tuition", "fees", None),
		],
	}
	for portal, rows in seeds.items():
		for i, (cat, title, msg, path, params) in enumerate(rows):
			notify(
				portal,
				cat,
				[USERS[portal][0]],
				title,
				msg,
				path=path,
				params=params,
				event_key=f"e2e-{portal}-{i}",
				now=True,
			)
	frappe.db.commit()
	print(
		json.dumps(
			{
				"password": PASSWORD,
				"users": {k: v[0] for k, v in USERS.items()},
				"ward": ward,
				"sids": sessions(),
			}
		)
	)


def sessions() -> dict:
	"""A signed-in session per test user. Faculty and students may only sign in with Google
	(slcm.utils.login_page), so the browser tests use these sid cookies instead of a password."""
	from frappe.sessions import Session
	from werkzeug.test import EnvironBuilder
	from werkzeug.wrappers import Request

	_guard()
	out = {}
	for key, (email, _role) in USERS.items():
		frappe.local.request = Request(
			EnvironBuilder(path="/", headers={"User-Agent": "slcm-e2e"}).get_environ()
		)
		frappe.local.request_ip = "127.0.0.1"
		frappe.local.form_dict = frappe._dict()
		session = Session(email, full_name="E2E", user_type="Website User")
		out[key] = session.sid
	frappe.local.request = None
	frappe.db.commit()
	return out


def seed_one(portal: str, title: str):
	"""One more notification for the portal's test user (the realtime test)."""
	from slcm.notifications.service import notify

	_guard()
	notify(
		portal,
		"Announcement",
		[USERS[portal][0]],
		title,
		"Sent while the page was open",
		event_key=f"e2e-live-{frappe.generate_hash(length=8)}",
		now=True,
	)
	frappe.db.commit()
