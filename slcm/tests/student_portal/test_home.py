"""Student Portal app, Home area: Dashboard, Announcements, Timetable, Profile, Documents.

bench --site <site> run-tests --module slcm.tests.student_portal.test_home
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from slcm.api import student_portal_home as api
from slcm.student_portal import announcements, dashboard, profile
from slcm.tests.student_portal.test_shell import _student, _user

STUDENT_USER = "sp-home-student@example.com"
OTHER_STUDENT_USER = "sp-home-other@example.com"
NOBODY = "sp-home-nobody@example.com"
ALL_PANELS = {k: 1 for k in dashboard.PANELS}


def _raw(doctype, name, **values):
	"""Insert a row without controller hooks (no notifications / validations), for seeding."""
	doc = frappe.get_doc({"doctype": doctype, "name": name, **values})
	doc.db_insert()
	return doc


class TestStudentPortalHome(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		_user(OTHER_STUDENT_USER, ["slcm_Student"])
		_user(NOBODY, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		self.other = _student(OTHER_STUDENT_USER)
		if not self.student or not self.other:
			self.skipTest("needs at least one Student Master to copy")
		# Shared records are reset per test (the class rolls back only at the end)
		frappe.db.delete("Student Parent", {"parent": self.student})
		frappe.db.set_value(
			"Student Master", self.student, {"personal_email": None, "official_email_id": None}
		)
		self._menu = {
			f: frappe.db.get_single_value("Student Portal Settings", f)
			for f in ("menu_profile", "menu_documents", "menu_dashboard")
		}

	def tearDown(self):
		frappe.set_user("Administrator")
		for f, v in self._menu.items():
			frappe.db.set_single_value("Student Portal Settings", f, v if v is not None else 1)

	# ── access ────────────────────────────────────────────────────────────
	def test_guest_refused(self):
		frappe.set_user("Guest")
		for fn in (
			api.get_dashboard,
			api.get_announcements,
			api.get_timetable,
			api.get_profile,
			api.get_documents,
		):
			with self.assertRaises(frappe.AuthenticationError):
				fn()

	def test_non_student_refused(self):
		frappe.set_user(NOBODY)
		for fn in (api.get_dashboard, api.get_profile, api.get_documents):
			with self.assertRaises(frappe.PermissionError):
				fn()
		with self.assertRaises(frappe.PermissionError):
			api.add_guardian(first_name="X", relation="Father")

	def test_switched_off_page_refused(self):
		frappe.db.set_single_value("Student Portal Settings", "menu_profile", 0)
		frappe.db.set_single_value("Student Portal Settings", "menu_documents", 0)
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			api.get_profile()
		with self.assertRaises(frappe.PermissionError):
			api.add_guardian(first_name="X", relation="Father")
		with self.assertRaises(frappe.PermissionError):
			api.get_documents()
		self.assertIn("panels", api.get_dashboard())

	def test_http_methods(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		self.assertEqual(list(allowed[api.add_guardian]), ["POST"])
		for fn in (
			api.get_dashboard,
			api.get_announcements,
			api.get_timetable,
			api.get_profile,
			api.get_documents,
		):
			self.assertEqual([m for m in allowed[fn] if m != "QUERY"], ["GET"])

	# ── dashboard ─────────────────────────────────────────────────────────
	def test_dashboard_shape(self):
		frappe.set_user(STUDENT_USER)
		d = dashboard.build(self.student, ALL_PANELS)
		for key in (
			"panels",
			"student",
			"kpis",
			"courses",
			"enrollment",
			"todays_classes",
			"week_classes",
			"upcoming_sessions",
			"fee_invoices",
			"ticker",
		):
			self.assertIn(key, d)
		for key in (
			"course_count",
			"total_outstanding",
			"outstanding_count",
			"has_dues",
			"avg_attendance",
			"cgpa",
		):
			self.assertIn(key, d["kpis"])
		self.assertIsInstance(d["kpis"]["total_outstanding"], float)

	def test_dashboard_panels_off_not_built(self):
		d = dashboard.build(self.student, {k: 0 for k in dashboard.PANELS})
		for key in ("courses", "enrollment", "todays_classes", "fee_invoices", "ticker"):
			self.assertNotIn(key, d)
		self.assertIsNone(d["kpis"]["cgpa"])

	def test_outstanding_matches_fees_page(self):
		amount, count = dashboard.outstanding(self.student)
		try:
			from slcm.student_portal.fees import outstanding_summary
		except ImportError:
			return
		fees_amount, fees_count = outstanding_summary(self.student)
		if fees_amount is not None:
			self.assertEqual((amount, count), (float(fees_amount), fees_count))

	def test_upcoming_sessions_only_own_classes(self):
		"""Regression: sessions were read site-wide (limit 10) with fields Attendance Session doesn't
		have, so the list was always empty; they must be the student's own classes only."""
		# Seeded here so the test also runs on a fresh site (CI) with no Classes
		mine, theirs = "SP-HOME-CLS-MINE", "SP-HOME-CLS-THEIRS"
		for name in (mine, theirs):
			if not frappe.db.exists("Classes", name):
				_raw("Classes", name, course_name=name)
		_raw("Attendance Summary", "SP-HOME-ASU-1", student=self.student, class_name=mine)
		tomorrow = add_days(today(), 1)
		_raw(
			"Attendance Session",
			"SP-HOME-AS-MINE",
			class_name=mine,
			session_date=tomorrow,
			session_status="Scheduled",
			session_start_time="09:00:00",
		)
		_raw(
			"Attendance Session",
			"SP-HOME-AS-THEIRS",
			class_name=theirs,
			session_date=tomorrow,
			session_status="Scheduled",
			session_start_time="08:00:00",
		)
		_raw(
			"Attendance Session",
			"SP-HOME-AS-OFF",
			class_name=mine,
			session_date=tomorrow,
			session_status="Cancelled",
			session_start_time="10:00:00",
		)
		d = dashboard.build(self.student, {"show_today_classes": 1})
		names = [s["name"] for s in d["upcoming_sessions"]]
		self.assertIn("SP-HOME-AS-MINE", names)
		self.assertNotIn("SP-HOME-AS-THEIRS", names)
		self.assertNotIn("SP-HOME-AS-OFF", names)
		self.assertEqual(d["upcoming_sessions"][names.index("SP-HOME-AS-MINE")]["from_time"], "9:00 AM")

	def test_todays_classes_not_capped(self):
		"""Regression: today's classes stopped at 6, so the dashboard's "View all N classes" count
		was wrong on busy days. Every class today comes back, in time order."""
		mine = "SP-HOME-CLS-DAY"
		if not frappe.db.exists("Classes", mine):
			_raw("Classes", mine, course_name=mine)
		_raw("Attendance Summary", "SP-HOME-ASU-DAY", student=self.student, class_name=mine)
		for h in range(8, 16):
			_raw(
				"Time Table",
				f"SP-HOME-TT-{h}",
				class_name=mine,
				schedule_date=today(),
				from_time=f"{h:02d}:00:00",
				to_time=f"{h:02d}:50:00",
			)
		d = dashboard.build(self.student, {"show_today_classes": 1})
		got = [c["name"] for c in d["todays_classes"] if c["name"].startswith("SP-HOME-TT-")]
		self.assertEqual(got, [f"SP-HOME-TT-{h}" for h in range(8, 16)])

	def test_fmt_time(self):
		from datetime import timedelta

		self.assertEqual(dashboard.fmt_time(timedelta(hours=13, minutes=5)), "1:05 PM")
		self.assertEqual(dashboard.fmt_time("00:30:00"), "12:30 AM")
		self.assertEqual(dashboard.fmt_time(None), "")

	# ── announcements ─────────────────────────────────────────────────────
	def _announcement(self, name, **kw):
		values = dict(
			title=name,
			announcement_type="General",
			priority="Normal",
			publish_date=today(),
			target_audience="All Students",
			is_active=1,
			content="<p>Hello</p>",
		)
		values.update(kw)
		return _raw("Student Announcement", name, **values)

	def test_announcement_audience(self):
		self._announcement("SP-HOME-ALL")
		self._announcement("SP-HOME-MINE", target_audience="Specific Student(s)")
		_raw(
			"Announcement Student Target",
			"SP-HOME-T1",
			parent="SP-HOME-MINE",
			parenttype="Student Announcement",
			parentfield="students",
			student=self.student,
		)
		self._announcement("SP-HOME-THEIRS", target_audience="Specific Student(s)")
		_raw(
			"Announcement Student Target",
			"SP-HOME-T2",
			parent="SP-HOME-THEIRS",
			parenttype="Student Announcement",
			parentfield="students",
			student=self.other,
		)
		self._announcement(
			"SP-HOME-PAST", expiry_date=add_days(today(), -3), publish_date=add_days(today(), -10)
		)

		frappe.set_user(STUDENT_USER)
		d = api.get_announcements()
		active = {a["name"]: a for a in d["announcements"]}
		self.assertIn("SP-HOME-ALL", active)
		self.assertIn("SP-HOME-MINE", active)
		self.assertEqual(active["SP-HOME-MINE"]["audience"], "For you")
		self.assertNotIn("SP-HOME-THEIRS", active)
		self.assertIn("SP-HOME-PAST", [a["name"] for a in d["past_announcements"]])
		self.assertNotIn("SP-HOME-THEIRS", [t["name"] for t in announcements.ticker(self.student)])

	def test_announcement_body_is_text(self):
		"""Regression (audit M2): entity-encoded markup became live HTML; the body is now text runs."""
		blocks = announcements.content_blocks(
			'<p>Marks &lt; 40 &lt;img src=x onerror=alert(1)&gt;</p><ul><li><a href="javascript:alert(1)">bad</a> '
			'<a href="https://example.com">good</a></li></ul><script>alert(1)</script>'
		)
		self.assertEqual(blocks[0]["runs"][0]["t"], "Marks < 40 <img src=x onerror=alert(1)>")
		self.assertEqual(blocks[1]["kind"], "li")
		links = [r.get("href") for r in blocks[1]["runs"]]
		self.assertIn("https://example.com", links)
		self.assertNotIn("javascript:alert(1)", links)
		self.assertFalse(any("alert(1)" == r["t"] for b in blocks for r in b["runs"]))

	# ── timetable ─────────────────────────────────────────────────────────
	def test_timetable_shape(self):
		frappe.db.set_value(
			"Student Master",
			self.student,
			{"official_email_id": "sp-home-off@example.com", "personal_email": "sp-home-me@example.com"},
		)
		frappe.set_user(STUDENT_USER)
		d = api.get_timetable()
		self.assertEqual(set(d), {"courses", "sync_emails", "default_view"})
		self.assertEqual(
			[e["email"] for e in d["sync_emails"]], ["sp-home-off@example.com", "sp-home-me@example.com"]
		)

	# ── profile ───────────────────────────────────────────────────────────
	def test_profile_shape_and_masking(self):
		frappe.db.set_value(
			"Student Master",
			self.student,
			{"bank_details_submitted": 1, "savings_account_number": "123456789012"},
		)
		frappe.set_user(STUDENT_USER)
		d = api.get_profile()
		self.assertEqual(d["bank"]["savings_account_number"], "•••• 9012")
		self.assertEqual(d["bank"]["prefill"], {})
		self.assertIn("Father", d["relations"])
		self.assertEqual(d["profile"]["login_email"], STUDENT_USER)

	def test_profile_hostel_room_number(self):
		"""Regression: the Hostel card showed the room's record name ("<Hostel>-RM-001") instead of
		its room number ("RM-001", as on the Hostel page)."""
		room = frappe.db.get_value("Hostel Room", {}, ["name", "room_number"], as_dict=True)
		if not room or room.name == room.room_number:
			self.skipTest("needs a Hostel Room")
		frappe.db.set_value("Student Master", self.student, {"is_hosteller": 1, "hostel_room": room.name})
		frappe.set_user(STUDENT_USER)
		self.assertEqual(api.get_profile()["profile"]["hostel_room"], room.room_number)

	def test_add_guardian_and_list(self):
		"""Regression: guardians never showed (the query asked for fields Student Parent lacks), and
		the last name was dropped."""
		frappe.set_user(STUDENT_USER)
		r = api.add_guardian(
			first_name="Ravi",
			last_name="Kumar",
			relation="Father",
			phone="+91 98450 12345",
			email="Ravi.K@Example.com",
			occupation="Teacher",
		)
		self.assertEqual(len(r["guardians"]), 1)
		g = api.get_profile()["guardians"][0]
		self.assertEqual(g["full_name"], "Ravi Kumar")
		self.assertEqual(g["email"], "ravi.k@example.com")
		self.assertEqual(frappe.db.get_value("Student Parent", g["name"], "parent"), self.student)

	def test_add_guardian_validation(self):
		frappe.set_user(STUDENT_USER)
		for bad in (
			dict(first_name="", relation="Father"),
			dict(first_name="A", relation="Uncle"),
			dict(first_name="A", relation="Mother", email="not-an-email"),
			dict(first_name="A", relation="Mother", phone="call me"),
			dict(first_name="A", relation="Mother", email=STUDENT_USER),
		):
			with self.assertRaises(frappe.ValidationError, msg=str(bad)):
				api.add_guardian(**bad)
		api.add_guardian(first_name="A", relation="Mother", email="mum@example.com")
		with self.assertRaises(frappe.ValidationError):
			api.add_guardian(first_name="B", relation="Guardian", email="MUM@example.com")
		for _ in range(profile.MAX_GUARDIANS - 1):
			api.add_guardian(first_name="G", relation="Guardian")
		with self.assertRaises(frappe.ValidationError):
			api.add_guardian(first_name="One too many", relation="Guardian")

	def test_add_guardian_only_own_record(self):
		frappe.set_user(STUDENT_USER)
		api.add_guardian(first_name="Own", relation="Father")
		self.assertFalse(frappe.db.exists("Student Parent", {"parent": self.other, "first_name": "Own"}))

	# ── documents ─────────────────────────────────────────────────────────
	def test_documents_shape(self):
		frappe.set_user(STUDENT_USER)
		d = api.get_documents()
		for key in ("id_card", "transcripts", "uploaded", "counts", "show_uploaded"):
			self.assertIn(key, d)
		from slcm.student_portal import documents

		off = documents.build(self.student, False)
		self.assertEqual(off["uploaded"], [])
		self.assertFalse(off["show_uploaded"])
