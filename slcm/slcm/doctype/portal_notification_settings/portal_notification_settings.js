// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Portal Notification Settings", {
	refresh(frm) {
		if (!frappe.user.has_role("System Manager")) return;
		frm.add_custom_button(__("Generate new keys"), () => {
			frappe.confirm(
				__("New keys stop push on every device that has it turned on today. People will need to turn notifications on again. Continue?"),
				() =>
					frappe
						.call({ method: "slcm.slcm.doctype.portal_notification_settings.portal_notification_settings.regenerate_vapid_keys" })
						.then((r) => {
							frappe.show_alert({ message: __("New keys generated. {0} devices need to turn push on again.", [r.message.expired]), indicator: "orange" });
							frm.reload_doc();
						})
			);
		});
	},
});
