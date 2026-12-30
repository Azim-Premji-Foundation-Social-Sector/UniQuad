// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Student Announcement", {
	refresh(frm) {
		// "Send again": notify the audience once more instead of creating a new announcement.
		// The server checks permission and that the announcement is live (send_again).
		if (frm.is_new() || !frm.doc.is_active || !frm.perm[0]?.write) return;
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
