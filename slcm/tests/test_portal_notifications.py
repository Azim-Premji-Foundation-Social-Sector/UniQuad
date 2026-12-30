# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Portal notifications (slcm/notifications, slcm/api/portal_notifications.py).

Run:  bench --site <site> run-tests --module slcm.tests.test_portal_notifications

Push is tested against a real HTTP server on 127.0.0.1 (allowed through site config
slcm_push_extra_hosts for the test only) that decrypts each push with the subscription's own
keys, so encryption, VAPID headers and the payload are checked end to end. No mocks.

Uses two Student Master records and one Faculty record (created when the site has none, e.g. in
CI); users, parent rows and links are created in the test and rolled back.

Rules:
  N1  A notification reaches only its recipients, in their portal, with a link inside that portal.
  N2  The same event twice gives each person one notification (event key).
  N3  A switched-off category, or one that isn't for that portal, sends nothing.
  N4  The feed API shows only the signed-in user's own notifications; read / dismiss only touch them.
  N5  Every API needs the portal's role; guests and unknown portals are refused.
  N6  Subscriptions: only push-service endpoints, valid keys, real portal members; a device that
      signs in as someone else moves to them; users remove only their own devices.
  N7  Push is delivered encrypted, with VAPID, to each active device of the portal.
  N8  410 expires the device; 429 is retried with backoff and then delivered; 4xx fails.
  N9  "Hide details on the lock screen" sends a generic text; push off keeps the in-app copy.
  N10 Portal Push Message: audience rules, recipient count, send, stats, schedule, cancel.
  N11 Business events: absence (recent only), payment, announcement targeting, condonation.
  N12 Links can't leave the portal; the student bell merges stored notifications.
  N13 The shared service worker is filled in per portal.
"""

import base64
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import frappe
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, now_datetime, nowdate

from slcm.api import portal_notifications as api
from slcm.notifications import events, tasks
from slcm.notifications.routes import build_link, safe_link
from slcm.notifications.service import clear_category_cache, notify
from slcm.slcm.doctype.classes.class_faculty import faculty_class_names
from slcm.tests.class_faculty_utils import set_class_faculty

PARENT = "nt-parent@example.com"
OTHER_PARENT = "nt-other-parent@example.com"
STUDENT = "nt-student@example.com"
FACULTY = "nt-faculty@example.com"

# ── A push service on 127.0.0.1 ──────────────────────────────────────────────


class PushService:
	"""Answers each path with a status from `behaviour` and keeps what it received."""

	def __init__(self):
		self.received = []
		self.behaviour = {}
		service = self

		class Handler(BaseHTTPRequestHandler):
			def do_POST(self):
				body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
				service.received.append(
					{
						"path": self.path,
						"headers": {k.lower(): v for k, v in self.headers.items()},
						"body": body,
					}
				)
				statuses = service.behaviour.get(self.path, [201])
				status = statuses.pop(0) if len(statuses) > 1 else statuses[0]
				self.send_response(status)
				self.send_header("Content-Length", "0")
				self.end_headers()

			def log_message(self, *args):
				pass

		self.server = HTTPServer(("127.0.0.1", 0), Handler)
		self.port = self.server.server_address[1]
		threading.Thread(target=self.server.serve_forever, daemon=True).start()

	def url(self, path):
		return f"http://127.0.0.1:{self.port}{path}"

	def stop(self):
		self.server.shutdown()


def b64url(raw: bytes) -> str:
	return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


class Browser:
	"""A browser's push subscription: its own key pair and auth secret, so it can decrypt."""

	def __init__(self, endpoint):
		self.key = ec.generate_private_key(ec.SECP256R1())
		self.auth = os.urandom(16)
		public = self.key.public_key().public_bytes(
			serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
		)
		self.subscription = {
			"endpoint": endpoint,
			"keys": {"p256dh": b64url(public), "auth": b64url(self.auth)},
		}

	def json(self):
		return json.dumps(self.subscription)

	def decrypt(self, body: bytes) -> dict:
		import http_ece

		return json.loads(
			http_ece.decrypt(body, private_key=self.key, auth_secret=self.auth, version="aes128gcm")
		)


class TestPortalNotifications(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.push = PushService()

	@classmethod
	def tearDownClass(cls):
		cls.push.stop()
		super().tearDownClass()

	def setUp(self):
		self.ward, self.other_ward = self.students()
		self.faculty = self.faculty_record()
		self.push.received.clear()
		self.push.behaviour.clear()
		frappe.local.conf["slcm_push_extra_hosts"] = ["127.0.0.1"]
		frappe.set_user("Administrator")

		for email, role in (
			(PARENT, "slcm_parent"),
			(OTHER_PARENT, "slcm_parent"),
			(STUDENT, "slcm_Student"),
			(FACULTY, "slcm_Faculty"),
		):
			if not frappe.db.exists("User", email):
				frappe.get_doc(
					{
						"doctype": "User",
						"email": email,
						"first_name": "NT",
						"user_type": "Website User",
						"send_welcome_email": 0,
					}
				).insert(ignore_permissions=True)
			frappe.get_doc("User", email).add_roles(role)
		frappe.db.delete("Student Parent", {"email": ["in", [PARENT, OTHER_PARENT]]})
		for ward, email in ((self.ward, PARENT), (self.other_ward, OTHER_PARENT)):
			frappe.get_doc(
				{
					"doctype": "Student Parent",
					"parent": ward,
					"parenttype": "Student Master",
					"parentfield": "parents",
					"email": email,
					"first_name": "NT",
					"idx": 99,
				}
			).db_insert()
		frappe.db.set_value("Student Master", {"user": STUDENT}, "user", None)
		frappe.db.set_value("Student Master", self.ward, {"user": STUDENT, "student_status": "Active"})
		frappe.db.set_value("Student Master", self.other_ward, "student_status", "Active")
		frappe.db.set_value("Faculty", {"user_id": FACULTY}, "user_id", None)
		frappe.db.set_value("Faculty", self.faculty, {"user_id": FACULTY, "status": "Active"})
		# IntegrationTestCase rolls back once per class: start every test from a clean slate
		users = [PARENT, OTHER_PARENT, STUDENT, FACULTY]
		frappe.db.delete("Portal Push Subscription", {"user": ["in", users]})
		frappe.db.delete("Notification Log", {"for_user": ["in", users]})
		frappe.db.delete("Portal Push Delivery Log", {"user": ["in", users]})
		for u in users:
			frappe.cache.delete_keys(f"slcm_push_count:{u}")
		frappe.db.set_single_value(
			"Portal Notification Settings", {"enabled": 1, "max_push_per_user_per_hour": 30}
		)
		frappe.db.set_value(
			"Portal Notification Category",
			{"name": ["is", "set"]},
			{"enabled": 1, "send_push": 1, "generic_lock_screen": 0},
		)
		clear_category_cache()
		frappe.clear_document_cache("Portal Notification Settings", "Portal Notification Settings")

	# Existing records on a dev site; minimal new ones on an empty site (CI), rolled back with the class
	def students(self):
		names = frappe.get_all("Student Master", pluck="name", limit=2, order_by="creation desc")
		for i in range(len(names), 2):
			doc = frappe.get_doc(
				{
					"doctype": "Student Master",
					"first_name": f"NT Student {i}",
					"email": f"nt-ward-{i}@example.com",
					"student_status": "Active",
				}
			)
			doc.insert(ignore_permissions=True)
			names.append(doc.name)
		return names

	def faculty_record(self):
		name = frappe.db.get_value("Faculty", {"status": "Active"}, "name")
		if not name:
			name = (
				frappe.get_doc(
					{
						"doctype": "Faculty",
						"faculty_id": "NT-FAC-1",
						"first_name": "NT",
						"email": "nt-fac@example.com",
						"status": "Active",
						"photo": "/assets/slcm/pwa/faculty/icon-192.png",
					}
				)
				.insert(ignore_permissions=True)
				.name
			)
		return str(name)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.conf.pop("slcm_push_extra_hosts", None)
		clear_category_cache()

	# helpers
	def logs(self, user, **filters):
		return frappe.get_all(
			"Notification Log",
			filters={"for_user": user, **filters},
			fields=["name", "title", "link", "slcm_portal", "read", "type", "slcm_dismissed"],
		)

	def subscribe(self, user, portal, path="/ok"):
		browser = Browser(self.push.url(path))
		frappe.set_user(user)
		api.register_subscription(portal, browser.json())
		frappe.set_user("Administrator")
		return browser

	# N1
	def test_reaches_only_recipients_in_their_portal(self):
		notify(
			"parent",
			"Student Absent",
			[PARENT, STUDENT, FACULTY, "Guest"],
			"Absent",
			"Contract Law",
			path="attendance",
			params={"ward": self.ward},
			event_key="t-n1",
		)
		parent_logs = self.logs(PARENT)
		self.assertEqual(len(parent_logs), 1)
		self.assertEqual(parent_logs[0].slcm_portal, "Parent")
		self.assertEqual(parent_logs[0].link, f"/parent-portal/attendance?ward={self.ward}")
		# The student and the faculty member have no Parent Portal role
		self.assertFalse(self.logs(STUDENT))
		self.assertFalse(self.logs(FACULTY))

	# N2
	def test_same_event_once(self):
		for _ in range(3):
			notify("parent", "Student Absent", [PARENT], "Absent", path="attendance", event_key="t-n2")
		self.assertEqual(len(self.logs(PARENT)), 1)
		# The database refuses a duplicate even past the check
		doc = frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": PARENT,
				"type": "Student Absent",
				"subject": "x",
				"slcm_portal": "Parent",
				"slcm_event_key": "t-n2",
			}
		)
		with self.assertRaises((frappe.DuplicateEntryError, frappe.UniqueValidationError)):
			doc.insert(ignore_permissions=True)

	# N3
	def test_disabled_or_foreign_category(self):
		frappe.db.set_value("Portal Notification Category", "Student Absent", "enabled", 0)
		clear_category_cache()
		self.assertFalse(notify("parent", "Student Absent", [PARENT], "x"))
		self.assertFalse(notify("faculty", "Student Absent", [FACULTY], "x"))  # parent-only category
		self.assertFalse(self.logs(PARENT) + self.logs(FACULTY))
		with self.assertRaises(frappe.ValidationError):
			notify("parent", "No Such Category", [PARENT], "x")

	def test_email_per_portal_switch(self):
		from unittest.mock import patch

		from slcm.notifications.constants import PORTAL_SETTINGS

		def send(category, key, title="Fees <b>paid</b>: A < B & C"):
			with patch("frappe.sendmail") as sendmail:
				notify("parent", category, [PARENT], title, "Term 1", path="fees", event_key=key)
			return sendmail.call_args_list

		frappe.db.set_single_value(PORTAL_SETTINGS["parent"], "email_portal_notifications", 1)
		calls = send("Payment Confirmation", "t-mail-1")
		self.assertEqual(len(calls), 1)
		mail = calls[0].kwargs
		log = self.logs(PARENT)[0]
		self.assertEqual(mail["recipients"], [frappe.db.get_value("User", PARENT, "email")])
		self.assertEqual((mail["reference_doctype"], mail["reference_name"]), ("Notification Log", log.name))
		# Opens the page in the Parent Portal and marks the notification read
		self.assertIn(f"/parent-portal/fees?n={log.name}", mail["message"])
		# Tags stripped, the rest escaped: never raw HTML from the notification text
		self.assertIn("Fees paid: A &lt; B &amp; C", mail["message"])
		self.assertNotIn("<b>", mail["message"])

		# Fee reminders already email from the fee scheduler: no second copy
		self.assertEqual(send("Fee Reminder", "t-mail-2"), [])

		# Switched off for the Parent Portal: in-app only
		frappe.db.set_single_value(PORTAL_SETTINGS["parent"], "email_portal_notifications", 0)
		self.assertEqual(send("Payment Confirmation", "t-mail-3"), [])
		self.assertEqual(len(self.logs(PARENT)), 3)
		frappe.db.set_single_value(PORTAL_SETTINGS["parent"], "email_portal_notifications", 1)

		# Really queued (not mocked): needs an outgoing Email Account, which a fresh CI site lacks
		if not frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}):
			frappe.get_doc(
				{
					"doctype": "Email Account",
					"email_account_name": "NT Outgoing",
					"email_id": "nt-outgoing@example.com",
					"enable_outgoing": 1,
					"default_outgoing": 1,
					"smtp_server": "smtp.example.com",
					"no_smtp_authentication": 1,
				}
			).insert(ignore_permissions=True)
		notify("parent", "Payment Confirmation", [PARENT], "Paid", path="fees", event_key="t-mail-4")
		name = frappe.db.get_value("Notification Log", {"for_user": PARENT, "slcm_event_key": "t-mail-4"})
		self.assertTrue(
			frappe.db.exists("Email Queue", {"reference_doctype": "Notification Log", "reference_name": name})
		)

	# N4
	def test_feed_is_own_only(self):
		notify("parent", "Announcement", [PARENT], "For me", "hello", event_key="t-n4a")
		notify("parent", "Announcement", [OTHER_PARENT], "Not mine", event_key="t-n4b")
		other = self.logs(OTHER_PARENT)[0].name
		frappe.set_user(PARENT)
		feed = api.get_feed("parent")
		self.assertEqual([i["title"] for i in feed["items"]], ["For me"])
		self.assertIn("?n=", feed["items"][0]["url"])
		self.assertEqual(api.get_unread_count("parent"), 1)
		self.assertEqual(api.mark_read("parent", json.dumps([other])), 0)  # someone else's: untouched
		self.assertEqual(api.mark_all_read("parent"), 1)
		self.assertEqual(api.get_unread_count("parent"), 0)
		self.assertEqual(api.get_feed("parent", status="unread")["items"], [])
		mine = feed["items"][0]["name"]
		self.assertEqual(api.mark_read("parent", json.dumps([mine]), read=0), 1)
		api.dismiss("parent", mine)
		self.assertEqual(api.get_feed("parent")["items"], [])
		api.dismiss("parent", mine, undo=1)
		self.assertEqual(len(api.get_feed("parent", search="hello")["items"]), 1)
		self.assertEqual(api.get_feed("parent", search="zzz")["items"], [])
		with self.assertRaises(frappe.DoesNotExistError):
			api.dismiss("parent", other)
		frappe.set_user("Administrator")
		self.assertEqual(self.logs(OTHER_PARENT)[0].read, 0)

	# N5
	def test_access(self):
		frappe.set_user(STUDENT)
		with self.assertRaises(frappe.PermissionError):
			api.get_feed("parent")  # no Parent Portal role
		with self.assertRaises(frappe.ValidationError):
			api.get_feed("admin")
		frappe.set_user("Guest")
		with self.assertRaises(frappe.AuthenticationError):
			api.get_unread_count("student")
		frappe.set_user(PARENT)
		with self.assertRaises(frappe.ValidationError):
			api.get_feed("parent", status="everything")
		with self.assertRaises(frappe.ValidationError):
			api.mark_read("parent", json.dumps(["x"] * 101))

	# N6
	def test_subscriptions(self):
		frappe.set_user(PARENT)
		good = Browser(self.push.url("/ok"))
		for bad in (
			"https://evil.example.com/push",
			"http://169.254.169.254/latest",
			"ftp://127.0.0.1/x",
			"not a url",
		):
			with self.assertRaises(frappe.ValidationError):
				api.register_subscription("parent", json.dumps({**good.subscription, "endpoint": bad}))
		with self.assertRaises(frappe.ValidationError):
			api.register_subscription(
				"parent", json.dumps({**good.subscription, "keys": {"p256dh": "short", "auth": "x"}})
			)
		with self.assertRaises(frappe.ValidationError):
			api.register_subscription("parent", "{not json")
		api.register_subscription("parent", good.json())
		devices = api.get_devices("parent")
		self.assertEqual(len(devices), 1)

		# A parent role without wards is not a parent: no devices
		frappe.set_user("Administrator")
		frappe.db.delete("Student Parent", {"email": OTHER_PARENT})
		frappe.set_user(OTHER_PARENT)
		with self.assertRaises(frappe.PermissionError):
			api.register_subscription("parent", Browser(self.push.url("/ok")).json())
		# ...and can't remove someone else's device
		self.assertFalse(api.unregister_subscription("parent", name=devices[0]["name"]))

		# The same browser signed in as another parent moves to them
		frappe.set_user("Administrator")
		frappe.get_doc(
			{
				"doctype": "Student Parent",
				"parent": self.other_ward,
				"parenttype": "Student Master",
				"parentfield": "parents",
				"email": OTHER_PARENT,
				"first_name": "NT",
				"idx": 98,
			}
		).db_insert()
		frappe.set_user(OTHER_PARENT)
		api.register_subscription("parent", good.json())
		frappe.set_user(PARENT)
		self.assertEqual(api.get_devices("parent"), [])
		frappe.set_user(OTHER_PARENT)
		self.assertTrue(api.unregister_subscription("parent", endpoint=good.subscription["endpoint"]))
		self.assertEqual(api.get_devices("parent"), [])

	# R1 (regression): two registrations of the same browser at once collided on the unique
	# endpoint hash ("Duplicate entry ... for key 'endpoint_hash'", HTTP 417). save_subscription
	# inserts first, so a second save of the same endpoint always takes the conflict path.
	def test_same_browser_registered_twice_at_once(self):
		from slcm.api.portal_notifications import save_subscription
		from slcm.notifications.webpush import endpoint_hash

		browser = Browser(self.push.url("/race"))
		h = endpoint_hash(browser.subscription["endpoint"])
		values = {
			"user": PARENT,
			"portal": "Parent",
			"endpoint": browser.subscription["endpoint"],
			"p256dh": browser.subscription["keys"]["p256dh"],
			"auth_secret": browser.subscription["keys"]["auth"],
			"status": "Active",
			"device_label": "Chrome on Linux",
		}
		first = save_subscription(h, values)
		frappe.local.message_log = []
		second = save_subscription(h, {**values, "user": OTHER_PARENT})
		self.assertEqual(first.name, second.name)
		# R2 (regression): the expected conflict left "Endpoint hash must be unique" in the response
		self.assertEqual(frappe.local.message_log, [])
		self.assertEqual(frappe.db.count("Portal Push Subscription", {"endpoint_hash": h}), 1)
		self.assertEqual(frappe.db.get_value("Portal Push Subscription", first.name, "user"), OTHER_PARENT)

	# R3: "Send again" on a Student Announcement notifies the audience once more, instead of
	# creating a new announcement (saving again sends nothing new: same event key)
	def test_student_announcement_send_again(self):
		from slcm.slcm.doctype.student_announcement.student_announcement import send_again

		ann = frappe.get_doc(
			{
				"doctype": "Student Announcement",
				"title": "Leave approved",
				"announcement_type": "Administrative",
				"content": "<p>Your leave request was <b>approved</b></p>",
				"priority": "Normal",
				"publish_date": nowdate(),
				"is_active": 1,
				"target_audience": "Specific Student(s)",
				"target_students": [{"student": self.ward}],
			}
		).insert()
		ann.save()  # saved again: still one
		lock = f"slcm:student-announcement-resend:{ann.name}"
		frappe.cache.delete_value(lock)
		self.assertEqual(len(self.logs(STUDENT, type="Announcement")), 1)

		self.assertEqual(send_again(ann.name), {"recipients": 1})
		self.assertEqual([x.title for x in self.logs(STUDENT, type="Announcement")], ["Leave approved"] * 2)
		self.assertTrue(
			frappe.db.exists(
				"Comment", {"reference_name": ann.name, "content": ["like", "%sent again to 1 student%"]}
			)
		)
		# A double click doesn't send twice
		with self.assertRaises(frappe.ValidationError):
			send_again(ann.name)
		frappe.cache.delete_value(lock)

		# Students (no write on announcements) can't send it
		frappe.set_user(STUDENT)
		with self.assertRaises(frappe.PermissionError):
			send_again(ann.name)
		frappe.set_user("Administrator")

		# Not live (inactive or expired): refused, nothing sent
		ann.db_set("is_active", 0)
		with self.assertRaises(frappe.ValidationError):
			send_again(ann.name)
		self.assertEqual(len(self.logs(STUDENT, type="Announcement")), 2)
		frappe.cache.delete_value(lock)

	# R4: Student Announcement reminders: validated times, sent once by the scheduler, skipped when
	# the announcement is no longer live, and the server owns status / sent on / recipients
	def test_student_announcement_reminders(self):
		def announcement(**extra):
			return frappe.get_doc(
				{
					"doctype": "Student Announcement",
					"title": "Fee due Friday",
					"announcement_type": "Administrative",
					"content": "<p>Pay the tuition fee by Friday</p>",
					"priority": "Normal",
					"publish_date": nowdate(),
					"expiry_date": add_days(nowdate(), 5),
					"is_active": 1,
					"target_audience": "Specific Student(s)",
					"target_students": [{"student": self.ward}],
					**extra,
				}
			)

		for bad in (add_to_date(now_datetime(), hours=-2), add_to_date(now_datetime(), days=10)):
			with self.assertRaises(frappe.ValidationError):  # in the past / after the expiry date
				announcement(reminders=[{"remind_at": bad}]).insert()

		ann = announcement(
			reminders=[
				{"remind_at": add_to_date(now_datetime(), hours=1), "status": "Sent", "recipients": 99},
				{"remind_at": add_to_date(now_datetime(), hours=2)},
			]
		).insert()
		first, second = ann.reminders
		self.assertEqual((first.status, first.recipients), ("Scheduled", 0))  # the browser can't set these
		self.assertEqual(len(self.logs(STUDENT, type="Announcement")), 1)  # published now

		# Not due yet: nothing happens
		events.send_due_announcement_reminders()
		self.assertEqual(frappe.db.get_value("Announcement Reminder", first.name, "status"), "Scheduled")

		# Due: sent once, even when the job runs twice
		frappe.db.set_value(
			"Announcement Reminder", first.name, "remind_at", add_to_date(now_datetime(), minutes=-1)
		)
		events.send_due_announcement_reminders()
		events.send_due_announcement_reminders()
		row = frappe.db.get_value(
			"Announcement Reminder", first.name, ["status", "recipients", "sent_on"], as_dict=True
		)
		self.assertEqual((row.status, row.recipients), ("Sent", 1))
		self.assertTrue(row.sent_on)
		self.assertEqual(len(self.logs(STUDENT, type="Announcement")), 2)
		self.assertTrue(
			frappe.db.exists(
				"Comment", {"reference_name": ann.name, "content": ["like", "%Reminder sent to 1 student%"]}
			)
		)

		# A form left open while it went out still says Scheduled: saving keeps it Sent
		ann.reminders[0].remind_at = frappe.db.get_value("Announcement Reminder", first.name, "remind_at")
		self.assertEqual(ann.reminders[0].status, "Scheduled")
		ann.save()
		self.assertEqual(frappe.db.get_value("Announcement Reminder", first.name, "status"), "Sent")
		# ...and a sent reminder can't be moved
		ann.reload()
		ann.reminders[0].remind_at = add_to_date(now_datetime(), hours=3)
		with self.assertRaises(frappe.ValidationError):
			ann.save()

		# The form's "Set reminder" (add_reminder): write permission, and a refused time adds nothing
		from slcm.slcm.doctype.student_announcement.student_announcement import add_reminder

		frappe.set_user(STUDENT)
		with self.assertRaises(frappe.PermissionError):
			add_reminder(ann.name, str(add_to_date(now_datetime(), hours=4)))
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.ValidationError):
			add_reminder(ann.name, str(add_to_date(now_datetime(), hours=-4)))
		self.assertEqual(frappe.db.count("Announcement Reminder", {"parent": ann.name}), 2)
		add_reminder(ann.name, str(add_to_date(now_datetime(), hours=4)))
		self.assertEqual(
			frappe.db.count("Announcement Reminder", {"parent": ann.name, "status": "Scheduled"}), 2
		)

		# No longer live: the reminder is skipped, nothing sent
		ann.reload()
		frappe.db.set_value("Student Announcement", ann.name, "is_active", 0)
		frappe.db.set_value(
			"Announcement Reminder", second.name, "remind_at", add_to_date(now_datetime(), minutes=-1)
		)
		events.send_due_announcement_reminders()
		self.assertEqual(frappe.db.get_value("Announcement Reminder", second.name, "status"), "Skipped")
		self.assertEqual(len(self.logs(STUDENT, type="Announcement")), 2)

	# N7
	def test_push_end_to_end(self):
		phone = self.subscribe(PARENT, "parent", "/phone")
		laptop = self.subscribe(PARENT, "parent", "/laptop")
		self.subscribe(STUDENT, "student", "/student")  # another portal: gets nothing
		notify(
			"parent",
			"Student Absent",
			[PARENT],
			"Aarav was marked absent",
			"Contract Law II",
			path="attendance",
			params={"ward": self.ward},
			event_key="t-n7",
			priority="Urgent",
		)
		self.assertEqual(sorted(r["path"] for r in self.push.received), ["/laptop", "/phone"])
		browsers = {"/phone": phone, "/laptop": laptop}
		for req in self.push.received:
			self.assertTrue(req["headers"].get("authorization", "").startswith("vapid t="), req["headers"])
			self.assertEqual(req["headers"]["urgency"], "high")
			self.assertEqual(req["headers"]["content-encoding"], "aes128gcm")
			self.assertEqual(req["headers"]["ttl"], str(24 * 3600))
			data = browsers[req["path"]].decrypt(req["body"])
			self.assertEqual(data["title"], "Aarav was marked absent")
			self.assertEqual(data["priority"], "Urgent")
			self.assertTrue(data["url"].startswith(f"/parent-portal/attendance?ward={self.ward}&n="))
		sent = frappe.get_all("Portal Push Delivery Log", filters={"user": PARENT}, pluck="status")
		self.assertEqual(sent, ["Sent", "Sent"])

	# N8
	def test_expired_retry_failed(self):
		self.push.behaviour = {"/gone": [410], "/busy": [429, 201], "/bad": [400]}
		self.subscribe(PARENT, "parent", "/gone")
		self.subscribe(PARENT, "parent", "/busy")
		self.subscribe(PARENT, "parent", "/bad")
		notify("parent", "Announcement", [PARENT], "Hello", event_key="t-n8")
		by_end = {}
		for r in frappe.get_all(
			"Portal Push Delivery Log",
			filters={"user": PARENT},
			fields=["name", "status", "subscription", "next_retry_at", "attempts"],
		):
			endpoint = frappe.db.get_value("Portal Push Subscription", r.subscription, "endpoint")
			by_end[endpoint.rsplit("/", 1)[-1]] = r
		self.assertEqual(by_end["gone"].status, "Expired")
		self.assertEqual(
			frappe.db.get_value("Portal Push Subscription", by_end["gone"].subscription, "status"), "Expired"
		)
		self.assertEqual(by_end["bad"].status, "Failed")
		self.assertEqual(by_end["busy"].status, "Retry")
		self.assertTrue(by_end["busy"].next_retry_at)
		# The retry job picks it up once it is due, and the second try gets through
		frappe.db.set_value(
			"Portal Push Delivery Log",
			by_end["busy"].name,
			"next_retry_at",
			add_to_date(now_datetime(), minutes=-1),
		)
		tasks.retry_push_deliveries()
		row = frappe.db.get_value(
			"Portal Push Delivery Log", by_end["busy"].name, ["status", "attempts"], as_dict=True
		)
		self.assertEqual((row.status, row.attempts), ("Sent", 2))

	# N9
	def test_generic_lock_screen_and_push_off(self):
		browser = self.subscribe(PARENT, "parent")
		frappe.db.set_value("Portal Notification Category", "Payment Confirmation", "generic_lock_screen", 1)
		clear_category_cache()
		notify(
			"parent",
			"Payment Confirmation",
			[PARENT],
			"Payment received: ₹ 62,500",
			"Receipt 1",
			event_key="t-n9a",
		)
		data = browser.decrypt(self.push.received[-1]["body"])
		self.assertNotIn("62,500", data["title"] + data["body"])
		self.assertEqual(data["title"], "New payment confirmation")

		# Category push off: in the portal, no push
		frappe.db.set_value("Portal Notification Category", "Announcement", "send_push", 0)
		clear_category_cache()
		count = len(self.push.received)
		notify("parent", "Announcement", [PARENT], "Quiet", event_key="t-n9b")
		self.assertEqual(len(self.push.received), count)
		self.assertEqual(len(self.logs(PARENT, type="Announcement")), 1)

		# Hourly cap
		frappe.db.set_single_value("Portal Notification Settings", "max_push_per_user_per_hour", 1)
		frappe.cache.delete_keys(f"slcm_push_count:{PARENT}")
		notify("parent", "Student Absent", [PARENT], "One", event_key="t-n9c")
		notify("parent", "Student Absent", [PARENT], "Two", event_key="t-n9d")
		self.assertEqual(len(self.push.received), count + 1)

	# N10
	def test_portal_push_message(self):
		def message(**kw):
			doc = frappe.get_doc(
				{
					"doctype": "Portal Push Message",
					"title": "Library open late",
					"message": "Until 11 PM.",
					"portal": "Parent",
					"category": "Announcement",
					"audience": "Students",
					"targets": [{"target_doctype": "Student Master", "target_name": self.ward}],
					**kw,
				}
			)
			return doc

		with self.assertRaises(frappe.ValidationError):
			message(
				audience="Departments", targets=[{"target_doctype": "SLCM Department", "target_name": "x"}]
			).insert()
		with self.assertRaises(frappe.ValidationError):
			message(targets=[{"target_doctype": "Programme", "target_name": "x"}]).insert()
		with self.assertRaises(frappe.ValidationError):
			message(open_page="https://evil.example.com").insert()
		with self.assertRaises(frappe.ValidationError):
			message(category="Course Assignment").insert()  # a faculty category

		doc = message(open_page="announcements")
		doc.insert()
		recipients = doc.resolve()  # the ward may also have real parents on this site
		self.assertIn(PARENT, recipients)
		self.assertNotIn(OTHER_PARENT, recipients)
		self.assertEqual(doc.preview_recipients()["count"], len(recipients))
		doc.submit()
		self.assertEqual((doc.status, doc.recipient_count), ("Queued", len(recipients)))
		from slcm.slcm.doctype.portal_push_message.portal_push_message import send_message

		send_message(doc.name)
		doc.reload()
		self.assertEqual((doc.status, doc.inapp_count), ("Sent", len(recipients)))
		log = self.logs(PARENT)[0]
		self.assertEqual(log.link, "/parent-portal/announcements")
		self.assertFalse(self.logs(OTHER_PARENT))
		with self.assertRaises(frappe.ValidationError):
			doc.cancel()

		later = message(scheduled_at=add_to_date(now_datetime(), hours=2))
		later.insert()
		later.submit()
		self.assertEqual(later.status, "Scheduled")
		tasks.send_scheduled_messages()
		self.assertEqual(frappe.db.get_value("Portal Push Message", later.name, "status"), "Scheduled")
		frappe.db.set_value(
			"Portal Push Message", later.name, "scheduled_at", add_to_date(now_datetime(), minutes=-1)
		)
		tasks.send_scheduled_messages()
		self.assertEqual(frappe.db.get_value("Portal Push Message", later.name, "status"), "Sent")

		cancel_me = message(scheduled_at=add_to_date(now_datetime(), hours=2))
		cancel_me.insert()
		cancel_me.submit()
		cancel_me.cancel()
		self.assertEqual(frappe.db.get_value("Portal Push Message", cancel_me.name, "status"), "Cancelled")

		# A faculty message to one faculty member
		fac = frappe.get_doc(
			{
				"doctype": "Portal Push Message",
				"title": "Grades due",
				"message": "By Friday.",
				"portal": "Faculty",
				"category": "Academic Task",
				"audience": "Faculty Members",
				"targets": [{"target_doctype": "Faculty", "target_name": self.faculty}],
			}
		)
		fac.insert()
		fac.submit()
		send_message(fac.name)
		self.assertEqual([x.title for x in self.logs(FACULTY)], ["Grades due"])

	# N11
	def test_business_events(self):
		# Class absence is off until Attendance Settings switches it on
		frappe.db.set_single_value("Attendance Settings", "notify_class_absence", 0)
		off = frappe.get_doc(
			{
				"doctype": "Student Attendance",
				"student": self.ward,
				"status": "Absent",
				"attendance_date": nowdate(),
			}
		)
		off.name = "ATT-NT-0"
		events.on_student_attendance(off)
		self.assertFalse(self.logs(PARENT) + self.logs(STUDENT))
		frappe.db.set_single_value("Attendance Settings", "notify_class_absence", 1)

		att = frappe.get_doc(
			{
				"doctype": "Student Attendance",
				"student": self.ward,
				"status": "Absent",
				"attendance_date": nowdate(),
				"student_name": "Test",
			}
		)
		att.name = "ATT-NT-1"
		events.on_student_attendance(att)
		self.assertEqual(len(self.logs(PARENT, type="Student Absent")), 1)
		self.assertIn(f"ward={self.ward}", self.logs(PARENT)[0].link)
		self.assertEqual(len(self.logs(STUDENT, type="Attendance Update")), 1)
		self.assertFalse(self.logs(OTHER_PARENT))
		old = frappe.get_doc(
			{
				"doctype": "Student Attendance",
				"student": self.ward,
				"status": "Absent",
				"attendance_date": add_days(nowdate(), -10),
			}
		)
		old.name = "ATT-NT-2"
		events.on_student_attendance(old)  # last month's register: no alert
		self.assertEqual(len(self.logs(PARENT, type="Student Absent")), 1)

		pay = frappe.get_doc(
			{"doctype": "Fee Payment", "student": self.ward, "paid_amount": 62500, "fee_component": "Tuition"}
		)
		pay.name = "PAY-NT-1"
		events.on_fee_payment_submit(pay)
		self.assertIn("62,500", self.logs(PARENT, type="Payment Confirmation")[0].title)
		self.assertEqual(len(self.logs(STUDENT, type="Payment Confirmation")), 1)

		ann = frappe.get_doc(
			{
				"doctype": "Student Announcement",
				"title": "Moot court",
				"content": "<p>Shortlist <b>out</b></p>",
				"priority": "Normal",
				"publish_date": nowdate(),
				"is_active": 1,
				"target_audience": "Specific Student(s)",
				"target_students": [{"student": self.ward}],
			}
		)
		ann.name = "ANN-NT-1"
		events.on_student_announcement(ann)
		events.on_student_announcement(ann)  # saved again: still one
		self.assertEqual([x.title for x in self.logs(STUDENT, type="Announcement")], ["Moot court"])
		future = frappe.get_doc(
			{
				"doctype": "Student Announcement",
				"title": "Later",
				"priority": "Normal",
				"publish_date": add_days(nowdate(), 3),
				"is_active": 1,
				"target_audience": "All Students",
			}
		)
		future.name = "ANN-NT-2"
		events.on_student_announcement(future)
		self.assertEqual(len(self.logs(STUDENT, type="Announcement")), 1)

		cls = (faculty_class_names(self.faculty) or [None])[0] or frappe.db.get_value("Classes", {}, "name")
		if cls:
			set_class_faculty(cls, self.faculty)
			cdn = frappe.get_doc(
				{
					"doctype": "Student Attendance Condonation",
					"student": self.ward,
					"class_name": cls,
					"student_name": "Aarav",
				}
			)
			cdn.name = "CDN-NT-1"
			events.on_condonation_submit(cdn)
			self.assertEqual([x.type for x in self.logs(FACULTY)], ["Approval Request"])
			self.assertIn("tab=condonation", self.logs(FACULTY)[0].link)

	# N12
	def test_links_and_student_bell(self):
		self.assertEqual(build_link("student", "/student-portal/fees"), "/student-portal/fees")
		for bad in ("https://evil.com", "//evil.com", "../app", "fees?x=1", "a\\b"):
			with self.assertRaises(frappe.ValidationError):
				build_link("parent", bad)
		self.assertEqual(safe_link("parent", "https://evil.com/parent-portal"), "/parent-portal")
		self.assertEqual(safe_link("parent", "/faculty-portal/x"), "/parent-portal")
		self.assertEqual(safe_link("parent", "/parent-portal/fees?ward=1"), "/parent-portal/fees?ward=1")

		notify(
			"student",
			"Timetable Change",
			[STUDENT],
			"Room changed",
			"Seminar Hall 2",
			path="timetable",
			event_key="t-n12",
		)
		frappe.set_user(STUDENT)
		from slcm.api.student_portal import get_portal_notifications

		items = get_portal_notifications()["notifications"]
		stored = [n for n in items if n.get("type") == "stored"]
		self.assertEqual(stored[0]["title"], "Room changed")
		self.assertTrue(stored[0]["link"].startswith("/student-portal/timetable?n="))
		self.assertEqual(stored[0]["read"], 0)

	# N13
	def test_service_worker_per_portal(self):
		from slcm.portal_pwa import render_service_worker
		from slcm.portal_pwa.student import build_manifest

		source = render_service_worker(
			"student", "/student", "/student-portal", "/assets/slcm/pwa/student", "O'Brien Portal", "#123456"
		)
		self.assertNotIn("__SLCM_", source)
		self.assertIn("const PORTAL_PATH = '/student-portal'", source)
		self.assertIn("O\\u0027Brien", source)
		self.assertIn("addEventListener('push'", source)
		manifest = build_manifest()
		self.assertEqual((manifest["scope"], manifest["start_url"]), ("/student", "/student-portal"))


class TestPortalNotificationsCompat(IntegrationTestCase):
	"""The API must import and work on any Frappe v16 the app supports, not only the newest."""

	def test_imports_without_user_based_rate_limit(self):
		# Frappe before v16.61: rate_limit() has no user_based argument. Using it made the whole
		# module fail to import ("Failed to get method ... unexpected keyword argument").
		import importlib
		from unittest.mock import patch

		import frappe.rate_limiter

		def old_rate_limit(key=None, limit=5, seconds=86400, methods="ALL", ip_based=True):
			return lambda fn: fn

		try:
			with patch.object(frappe.rate_limiter, "rate_limit", old_rate_limit):
				importlib.reload(api)
		finally:
			importlib.reload(api)

	def test_per_user_limit(self):
		from unittest.mock import patch

		calls = []

		@api._per_user_limit(limit=2, seconds=60)
		def endpoint():
			calls.append(frappe.session.user)
			return True

		frappe.cache.delete_keys("slcm_rl:")
		with patch.object(frappe.local, "request", object(), create=True):
			self.assertTrue(endpoint())
			self.assertTrue(endpoint())
			with self.assertRaises(frappe.RateLimitExceededError):
				endpoint()
			# Another user has their own allowance
			frappe.set_user("Guest")
			try:
				self.assertTrue(endpoint())
			finally:
				frappe.set_user("Administrator")
		frappe.cache.delete_keys("slcm_rl:")
		self.assertEqual(len(calls), 3)
