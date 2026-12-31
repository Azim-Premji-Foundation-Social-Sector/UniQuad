"""Student Portal, Services area: Hostel Management, Venue Booking, Placements (Helpdesk has no API).

bench --site <site> run-tests --module slcm.tests.student_portal.test_services
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, now_datetime

from slcm.api import student_portal as sp_api
from slcm.api import student_portal_services as api
from slcm.tests.student_portal.test_shell import _student, _user

STUDENT_USER = "sp-svc-student@example.com"
OTHER_USER = "sp-svc-other@example.com"
NOBODY_USER = "sp-svc-nobody@example.com"
VENUE_OPEN = "SP-SVC Test Room Open"
VENUE_CLOSED = "SP-SVC Test Room Staff"
VENUE_TYPE = "SP-SVC Test Type"


def _venue_type():
	"""An open Venue Type (no Allowed Roles) of the tests' own: Venue Type is not a fixture, so a
	fresh site has none."""
	if not frappe.db.exists("Venue Type", VENUE_TYPE):
		frappe.get_doc({"doctype": "Venue Type", "venue_type_name": VENUE_TYPE, "is_active": 1}).insert(
			ignore_permissions=True
		)
	return VENUE_TYPE


def _venue(name, role):
	existing = frappe.db.get_value("Venue Master", {"venue_name_or_number": name}, "name")
	if existing:
		return existing
	vtype = _venue_type()
	doc = frappe.get_doc({
		"doctype": "Venue Master", "venue_name_or_number": name, "venue_type": vtype,
		"is_active": 1, "capacity": 40, "allowed_roles": [{"role": role}],
	})
	doc.flags.ignore_mandatory = True
	doc.insert(ignore_permissions=True)
	return doc.name


def _slot(days, hours=2):
	start = add_to_date(add_days(now_datetime(), days).replace(hour=10, minute=0, second=0, microsecond=0), hours=0)
	return str(start), str(add_to_date(start, hours=hours))


def _booking(student, venue, days, status="Pending Allotment", owner=None):
	start, end = _slot(days)
	doc = frappe.get_doc({
		"doctype": "Venue Booking", "event_name": f"SP-SVC {days}", "venue_type": frappe.db.get_value("Venue Master", venue, "venue_type"),
		"venue": venue, "start_datetime": start, "end_datetime": end, "expected_attendees": 10,
		"requester_type": "Student", "student": student,
	})
	doc.insert(ignore_permissions=True)
	if status != "Pending Allotment":
		frappe.db.set_value("Venue Booking", doc.name, "status", status)
	if owner:
		frappe.db.set_value("Venue Booking", doc.name, "owner", owner)
	return doc.name


def _upload(user, name="sp-svc.txt"):
	f = frappe.get_doc({"doctype": "File", "file_name": name, "content": f"sp-svc {name} {frappe.generate_hash()}".encode(), "is_private": 1})
	f.insert(ignore_permissions=True)
	frappe.db.set_value("File", f.name, "owner", user)
	return f.file_url


class TestServicesAccess(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		_user(NOBODY_USER, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		if not self.student:
			self.skipTest("needs at least one Student Master to copy")
		self._menu = {k: frappe.db.get_single_value("Student Portal Settings", k) for k in ("menu_venue_booking", "menu_placement")}

	def tearDown(self):
		frappe.set_user("Administrator")
		for k, v in self._menu.items():
			frappe.db.set_single_value("Student Portal Settings", k, 1 if v is None else v)

	def test_guest_refused(self):
		frappe.set_user("Guest")
		for fn in (api.get_hostel, api.get_venue_bookings, api.get_placement):
			with self.assertRaises(frappe.AuthenticationError):
				fn()

	def test_non_student_refused(self):
		frappe.set_user(NOBODY_USER)
		for fn in (api.get_hostel, api.get_venue_bookings, api.get_placement):
			with self.assertRaises(frappe.PermissionError):
				fn()

	def test_switched_off_pages_refused(self):
		frappe.db.set_single_value("Student Portal Settings", "menu_venue_booking", 0)
		frappe.db.set_single_value("Student Portal Settings", "menu_placement", 0)
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			api.get_venue_bookings()
		with self.assertRaises(frappe.PermissionError):
			sp_api.cancel_venue_booking("anything")
		with self.assertRaises(frappe.PermissionError):
			api.get_placement()
		with self.assertRaises(frappe.PermissionError):
			api.apply_for_opportunity("anything")
		# Hostel has no switch
		self.assertIn("is_hosteller", api.get_hostel())

	def test_writes_are_post_only(self):
		# Regression: the old writes accepted GET (a link on another site could trigger them)
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		for fn in (api.submit_hostel_complaint, api.submit_hostel_leave_request, api.apply_for_opportunity,
				   sp_api.submit_venue_booking, sp_api.cancel_venue_booking, sp_api.update_venue_booking_attachment,
				   sp_api.request_venue_swap, sp_api.cancel_venue_swap_request, sp_api.create_support_ticket):
			self.assertEqual(list(allowed[fn]), ["POST"], fn.__name__)
		for fn in (api.get_hostel, api.get_venue_bookings, api.get_placement):
			self.assertEqual([m for m in allowed[fn] if m != "QUERY"], ["GET"], fn.__name__)


class TestHostel(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		if not self.student:
			self.skipTest("needs at least one Student Master to copy")
		frappe.db.set_value("Student Master", self.student, {"is_hosteller": 0, "hostel": None, "hostel_room": None})
		frappe.db.delete("Hostel Complaint", {"student": self.student})

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_not_resident(self):
		frappe.set_user(STUDENT_USER)
		out = api.get_hostel()
		self.assertFalse(out["is_hosteller"])
		self.assertNotIn("hostel", out)

	def test_resident_shape(self):
		if not frappe.db.exists("Hostel", "SP-SVC Hall"):
			frappe.get_doc({"doctype": "Hostel", "hostel_name": "SP-SVC Hall", "hall_leader_name": "Asha",
							"hall_leader_contact": "+91 90000 00000"}).insert(ignore_permissions=True, ignore_mandatory=True)
		frappe.db.set_value("Student Master", self.student, {
			"is_hosteller": 1, "hostel": "SP-SVC Hall", "hostel_block": "B", "key_number": "K7",
			"allocation_date": add_days(now_datetime().date(), -40), "keys_handed_over": 1, "hostel_remarks": "Quiet hours 10pm",
		})
		frappe.set_user(STUDENT_USER)
		out = api.get_hostel()
		self.assertTrue(out["is_hosteller"])
		self.assertEqual(out["hostel"]["name"], "SP-SVC Hall")
		self.assertEqual(out["hostel"]["block"], "B")
		self.assertEqual(out["key_number"], "K7")
		self.assertTrue(out["keys_handed_over"])
		self.assertEqual(out["allocation"]["remarks"], "Quiet hours 10pm")
		self.assertEqual(out["hall_leader"]["name"], "Asha")
		self.assertIn("month", out["tenure"])
		self.assertEqual(out["complaints"], [])

	def test_complaint_validation_and_owner(self):
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.ValidationError):
			api.submit_hostel_complaint("Bogus", "Low", "x")
		with self.assertRaises(frappe.ValidationError):
			api.submit_hostel_complaint("Food", "Low", "   ")
		res = api.submit_hostel_complaint("Food", "High", "Cold dinner")
		self.assertEqual(frappe.db.get_value("Hostel Complaint", res["name"], "student"), self.student)
		self.assertEqual(api.get_hostel()["complaints"][0]["type"], "Food")

	def test_leave_dates_validated(self):
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.ValidationError):
			# Regression: the old code compared strings
			api.submit_hostel_leave_request("2027-01-10", "2027-01-09", "x")
		res = api.submit_hostel_leave_request("2027-01-09", "2027-01-10", "home")
		self.assertEqual(frappe.db.get_value("Hostel Leave Request", res["name"], "student"), self.student)


class TestVenueBooking(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		_user(OTHER_USER, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		self.other = _student(OTHER_USER)
		if not self.student or not self.other:
			self.skipTest("needs at least one Student Master to copy")
		self.open = _venue(VENUE_OPEN, "slcm_Student")
		self.closed = _venue(VENUE_CLOSED, "AAD")
		frappe.db.delete("Venue Booking", {"venue": ["in", [self.open, self.closed]]})
		frappe.db.set_single_value("Student Portal Settings", "menu_venue_booking", 1)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _submit(self, venue=None, days=30, **kw):
		start, end = _slot(days)
		args = {"event_name": "Study group", "venue_type": frappe.db.get_value("Venue Master", venue or self.open, "venue_type"),
				"room": venue or self.open, "start_datetime": start, "end_datetime": end, "expected_attendees": 5}
		args.update(kw)
		return sp_api.submit_venue_booking(**args)

	def test_list_shows_only_own(self):
		mine = _booking(self.student, self.open, 20)
		theirs = _booking(self.other, self.open, 21)
		frappe.set_user(STUDENT_USER)
		out = api.get_venue_bookings()
		names = [b["name"] for b in out["bookings"]]
		self.assertIn(mine, names)
		self.assertNotIn(theirs, names)
		row = next(b for b in out["bookings"] if b["name"] == mine)
		self.assertEqual(row["venue_name"], VENUE_OPEN)
		self.assertTrue(row["can_cancel"])
		self.assertTrue(row["start"]["label"])
		self.assertEqual(out["counts"]["pending"], 1)
		self.assertTrue(out["venue_types"])

	def test_submit_and_cancel_own(self):
		frappe.set_user(STUDENT_USER)
		name = self._submit()["name"]
		doc = frappe.get_doc("Venue Booking", name)
		self.assertEqual((doc.student, doc.status, doc.expected_attendees), (self.student, "Pending Allotment", 5))
		self.assertEqual(sp_api.cancel_venue_booking(name)["status"], "Cancelled")
		with self.assertRaises(frappe.ValidationError):
			sp_api.cancel_venue_booking(name)

	def test_cannot_touch_other_students_booking(self):
		theirs = _booking(self.other, self.open, 22)
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			sp_api.cancel_venue_booking(theirs)
		with self.assertRaises(frappe.PermissionError):
			sp_api.update_venue_booking_attachment(theirs, "/files/x.pdf")
		self.assertEqual(frappe.db.get_value("Venue Booking", theirs, "status"), "Pending Allotment")

	def test_submit_applies_picker_rules(self):
		# Regression: any active venue could be requested (the venue's allowed roles were ignored)
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.ValidationError):
			self._submit(venue=self.closed)
		with self.assertRaises(frappe.ValidationError):
			self._submit(expected_attendees=0)
		with self.assertRaises(frappe.ValidationError):
			self._submit(expected_attendees=500)  # bigger than the room
		with self.assertRaises(frappe.ValidationError):
			self._submit(reason="x" * 501)

	def test_attachment_must_be_own_upload(self):
		mine = _upload(STUDENT_USER, "sp-svc-mine.txt")
		theirs = _upload(OTHER_USER, "sp-svc-theirs.txt")
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.ValidationError):
			self._submit(attachment="javascript:alert(1)")
		with self.assertRaises(frappe.ValidationError):
			self._submit(attachment=theirs)
		name = self._submit(attachment=mine)["name"]
		self.assertEqual(frappe.db.get_value("Venue Booking", name, "attachment"), mine)
		self.assertEqual(frappe.db.get_value("File", {"file_url": mine}, "attached_to_name"), name)
		mine2 = _upload(STUDENT_USER, "sp-svc-mine2.txt")
		frappe.set_user(STUDENT_USER)
		sp_api.update_venue_booking_attachment(name, mine2)
		self.assertEqual(frappe.db.get_value("Venue Booking", name, "attachment"), mine2)

	def test_room_search_without_txt(self):
		# Regression: the portals drop empty query parameters, so txt="" never arrived and the room
		# search failed with "missing 1 required positional argument: 'txt'"
		from slcm.slcm.doctype.venue_booking.venue_booking import get_venue_query

		frappe.set_user(STUDENT_USER)
		vtype = frappe.db.get_value("Venue Master", self.open, "venue_type")
		rooms = get_venue_query(doctype="Venue Booking", searchfield="name", start=0, page_len=100,
								filters={"venue_type": vtype, "expected_attendees": 5})
		values = [r.value for r in rooms]
		self.assertIn(self.open, values)
		self.assertNotIn(self.closed, values)  # not open to students

	def test_availability_uses_real_statuses(self):
		# Regression: it filtered 'Pending'/'Approved', which no booking has, so it never found a clash
		_booking(self.other, self.open, 25, status="Allotted")
		start, end = _slot(25)
		frappe.set_user(STUDENT_USER)
		res = sp_api.check_room_availability(self.open, start, end)
		self.assertEqual(len(res["conflicts"]), 1)
		self.assertNotIn("event_name", res["conflicts"][0])

	def test_allotted_booking_locked_for_student(self):
		# Regression: a student could move an Allotted booking through /api/resource and it stayed Allotted
		name = _booking(self.student, self.open, 26, status="Allotted")
		frappe.set_user(STUDENT_USER)
		doc = frappe.get_doc("Venue Booking", name)
		start, end = _slot(27)
		doc.start_datetime, doc.end_datetime = start, end
		with self.assertRaises(frappe.PermissionError):
			doc.save(ignore_permissions=True)
		# Text fields stay editable
		doc.reload()
		doc.reason = "Updated agenda"
		doc.save(ignore_permissions=True)


class TestPlacement(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		if not self.student:
			self.skipTest("needs at least one Student Master to copy")
		frappe.db.set_single_value("Student Portal Settings", "menu_placement", 1)
		frappe.db.delete("Placement Application", {"student": self.student})
		frappe.db.delete("Student Placement Profile", {"name": self.student})
		if not frappe.db.exists("SLCM Company", "SP-SVC Firm"):
			frappe.get_doc({"doctype": "SLCM Company", "company_name": "SP-SVC Firm", "industry": "Legal"}).insert(ignore_permissions=True, ignore_mandatory=True)
		self.opp = self._opportunity(-1, 10)
		self.closed = self._opportunity(-10, -1, company="SP-SVC Firm Closed")

	def tearDown(self):
		frappe.set_user("Administrator")

	def _opportunity(self, start_days, end_days, company="SP-SVC Firm"):
		if not frappe.db.exists("SLCM Company", company):
			frappe.get_doc({"doctype": "SLCM Company", "company_name": company, "industry": "Legal"}).insert(ignore_permissions=True, ignore_mandatory=True)
		frappe.db.delete("Placement Opportunity", {"company": company})
		doc = frappe.get_doc({
			"doctype": "Placement Opportunity", "company": company, "opportunity_type": "Internship",
			"application_start": add_days(now_datetime(), start_days), "application_end": add_days(now_datetime(), end_days),
			"status": "Open", "compensation": 25000, "location": "Bengaluru",
		})
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc.name

	def _profile(self, resume="/files/sp-svc-cv.pdf"):
		doc = frappe.get_doc({"doctype": "Student Placement Profile", "student": self.student, "cgpa": 7.5,
							  "resume": resume, "linkedin_url": "javascript:alert(1)"})
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc

	def test_page_loads(self):
		# Regression: every load raised NameError ('now' was never imported)
		frappe.set_user(STUDENT_USER)
		out = api.get_placement()
		self.assertIsNone(out["profile"])
		opp = next(o for o in out["opportunities"] if o["name"] == self.opp)
		self.assertEqual(opp["company_name"], "SP-SVC Firm")
		self.assertFalse(opp["is_closed"])
		self.assertTrue(next(o for o in out["opportunities"] if o["name"] == self.closed)["is_closed"])
		self.assertGreaterEqual(out["counts"]["open"], 1)

	def test_apply_needs_profile_resume(self):
		# Regression: Apply never sent the mandatory resume, so every application failed
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.ValidationError):
			api.apply_for_opportunity(self.opp)
		frappe.set_user("Administrator")
		self._profile()
		frappe.set_user(STUDENT_USER)
		res = api.apply_for_opportunity(self.opp)
		self.assertEqual(frappe.db.get_value("Placement Application", res["name"], "resume_used"), "/files/sp-svc-cv.pdf")
		with self.assertRaises(frappe.ValidationError):
			api.apply_for_opportunity(self.opp)  # twice
		with self.assertRaises(frappe.ValidationError):
			api.apply_for_opportunity(self.closed)  # deadline passed
		out = api.get_placement()
		self.assertEqual(out["counts"]["applied"], 1)
		self.assertEqual(out["applications"][0]["company_name"], "SP-SVC Firm")
		self.assertTrue(next(o for o in out["opportunities"] if o["name"] == self.opp)["already_applied"])
		self.assertEqual(out["profile"]["linkedin_url"], "")  # unsafe link dropped

	def test_student_cannot_verify_own_profile(self):
		# Regression: a student could set profile_status = Verified through /api/resource
		frappe.set_user(STUDENT_USER)
		doc = frappe.get_doc({"doctype": "Student Placement Profile", "student": self.student, "cgpa": 9,
							  "resume": "/files/cv.pdf", "profile_status": "Verified"})
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		self.assertEqual(doc.profile_status, "Draft")
		doc.profile_status = "Verified"
		with self.assertRaises(frappe.PermissionError):
			doc.save(ignore_permissions=True)
		frappe.set_user("Administrator")
		doc.reload()
		doc.profile_status = "Verified"
		doc.save(ignore_permissions=True)
		self.assertEqual(doc.profile_status, "Verified")
