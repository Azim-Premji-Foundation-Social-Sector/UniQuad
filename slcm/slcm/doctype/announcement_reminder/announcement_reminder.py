# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class AnnouncementReminder(Document):
	"""A scheduled re-send of a Student Announcement's notification (sent by
	slcm.notifications.events.send_due_announcement_reminders)."""

	pass
