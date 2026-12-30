// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Student Announcement", {
	refresh(frm) {
		// "Send again": notify the audience once more instead of creating a new announcement.
		// The server checks permission and that the announcement is live (send_again).
		if (frm.is_new() || !frm.doc.is_active || !frm.perm[0]?.write) return;
		frm.add_custom_button(__("Set reminder"), () => set_reminder(frm));
		frm.add_custom_button(__("Send again"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Save your changes first, then send the announcement again."));
				return;
			}
			frappe.confirm(
				__(
					"Send this announcement again to its audience? Each student gets a new notification in the portal, a push notification, and an email if portal emails are on."
				),
				() =>
					frappe
						.call({
							method: "slcm.slcm.doctype.student_announcement.student_announcement.send_again",
							type: "POST",
							args: { name: frm.doc.name },
							freeze: true,
							freeze_message: __("Sending..."),
						})
						.then((r) => {
							const n = r.message?.recipients || 0;
							frappe.show_alert({ message: __("Sent again to {0} student(s).", [n]), indicator: "green" });
							frm.reload_doc();
						})
			);
		});
	},
});

// "Set reminder": the server adds an Announcement Reminder row and saves (add_reminder), so a
// refused time leaves the form untouched. The scheduler sends it (every 5 minutes,
// slcm.notifications.events.send_due_announcement_reminders).
function set_reminder(frm) {
	if (frm.is_dirty()) {
		frappe.msgprint(__("Save your changes first, then set a reminder."));
		return;
	}
	const tomorrow_9am = moment().add(1, "day").set({ hour: 9, minute: 0, second: 0 });
	const dialog = new frappe.ui.Dialog({
		title: __("Set reminder"),
		fields: [
			{
				fieldname: "remind_at",
				fieldtype: "Datetime",
				label: __("Remind at"),
				reqd: 1,
				default: tomorrow_9am.format("YYYY-MM-DD HH:mm:ss"),
				description: __(
					"The announcement's audience gets its notification again at this time: in the portal, as a push notification, and by email if portal emails are on."
				),
			},
		],
		primary_action_label: __("Set reminder"),
		primary_action({ remind_at }) {
			frappe
				.call({
					method: "slcm.slcm.doctype.student_announcement.student_announcement.add_reminder",
					type: "POST",
					args: { name: frm.doc.name, remind_at },
					freeze: true,
				})
				.then(() => {
					dialog.hide();
					frappe.show_alert({
						message: __("Reminder set for {0}.", [frappe.datetime.str_to_user(remind_at)]),
						indicator: "green",
					});
					frm.reload_doc();
				});
		},
	});
	dialog.show();
}
