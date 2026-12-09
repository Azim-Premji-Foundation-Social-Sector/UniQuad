"""Portal keys and the fixed list of notification categories.

Categories are defined here, not by users or admins: code fires them from business events. Admins
can switch a category off, turn its push off, or hide its text on the lock screen (Portal
Notification Category). Portal users can't choose categories at all; they can only turn push on
or off for their own devices.

This module must stay import-light: hooks.py reads CATEGORY_NAMES.
"""

# Portal key -> the label stored on Notification Log.slcm_portal
PORTAL_LABELS = {"parent": "Parent", "faculty": "Faculty", "student": "Student"}
PORTAL_KEYS = tuple(PORTAL_LABELS)

PRIORITIES = ("Normal", "Important", "Urgent")

# Each portal's settings Single: its "Email portal notifications" switch (email_portal_notifications)
PORTAL_SETTINGS = {
	"parent": "Parent Portal Settings",
	"faculty": "Faculty Portal Settings",
	"student": "Student Portal Settings",
}

# Categories whose source already sends its own email (fee reminder templates, the RFID alert):
# the notification email would be a second copy, so these never email from here.
EMAILED_ELSEWHERE = frozenset({"Fee Reminder", "Campus Entry and Exit"})

# name (also the Notification Type name), portals, lucide icon, default priority, description
CATEGORIES = [
	("Student Absent", ("parent",), "user-x", "Important", "A ward was marked absent in a class."),
	(
		"Attendance Update",
		("student",),
		"clipboard-check",
		"Normal",
		"The student was marked absent in a class.",
	),
	(
		"Attendance Shortage",
		("parent", "student"),
		"triangle-alert",
		"Important",
		"Attendance fell below the required level.",
	),
	(
		"Exam Timetable",
		("parent", "student"),
		"calendar-days",
		"Normal",
		"An exam timetable was published or changed.",
	),
	("Exam Schedule", ("faculty",), "calendar-clock", "Normal", "Invigilation and exam duties."),
	("Results Published", ("parent", "student"), "award", "Normal", "Results or grade cards were published."),
	("Grades Updated", ("parent", "student"), "file-text", "Normal", "Marks or grades changed."),
	("Fee Reminder", ("parent", "student"), "wallet", "Normal", "A fee is due or overdue."),
	("Payment Confirmation", ("parent", "student"), "circle-check", "Normal", "A fee payment was received."),
	("Campus Entry and Exit", ("parent",), "door-open", "Normal", "RFID entry, exit and no-swipe alerts."),
	("Course Enrolment", ("student",), "graduation-cap", "Normal", "The student was enrolled in a course."),
	("Timetable Change", ("faculty", "student"), "clock", "Normal", "A class moved, was cancelled or added."),
	("Course Assignment", ("faculty",), "book-open", "Normal", "A course or class was assigned."),
	(
		"Attendance Reminder",
		("faculty",),
		"clipboard-clock",
		"Normal",
		"Attendance sessions are waiting to be marked.",
	),
	(
		"Approval Request",
		("faculty",),
		"inbox",
		"Important",
		"A request is waiting for the faculty member's decision.",
	),
	(
		"Academic Task",
		("faculty",),
		"list-todo",
		"Normal",
		"Course outlines, grade submission and similar tasks.",
	),
	(
		"Student Notice",
		("faculty",),
		"users",
		"Normal",
		"News about students in the faculty member's classes.",
	),
	(
		"Announcement",
		("parent", "faculty", "student"),
		"megaphone",
		"Normal",
		"Announcements from the institution.",
	),
	(
		"Important Notice",
		("parent", "faculty", "student"),
		"siren",
		"Urgent",
		"Urgent notices such as closures.",
	),
]

CATEGORY_NAMES = [c[0] for c in CATEGORIES]

# Portal Push Message audience -> the DocType its targets come from (None: no targets)
AUDIENCE_DOCTYPES = {
	"All": None,
	"Programmes": "Programme",
	"Batches": "SLCM Batch",
	"Courses": "Course",
	"Academic Years": "Academic Year",
	"Departments": "SLCM Department",
	"Students": "Student Master",
	"Faculty Members": "Faculty",
	"Users": "User",
}
AUDIENCES_BY_PORTAL = {
	"parent": ("All", "Programmes", "Batches", "Courses", "Academic Years", "Students", "Users"),
	"student": ("All", "Programmes", "Batches", "Courses", "Academic Years", "Students", "Users"),
	"faculty": ("All", "Departments", "Faculty Members", "Users"),
}

# Push services a subscription endpoint may point at (the server POSTs to it: an allowlist keeps
# a crafted "subscription" from making the server call internal addresses).
PUSH_HOST_SUFFIXES = (
	"fcm.googleapis.com",
	"android.googleapis.com",
	"push.services.mozilla.com",
	"notify.windows.com",
	"push.apple.com",
)

MAX_TITLE = 140
MAX_MESSAGE = 500
MAX_ATTEMPTS = 3
