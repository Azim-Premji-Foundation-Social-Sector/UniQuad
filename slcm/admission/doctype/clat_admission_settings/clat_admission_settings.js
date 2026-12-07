// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt
// Look: coloured tabs with icons and NLS maroon buttons (slcm/public/js/clat_form_theme.js).

frappe.ui.form.on("CLAT Admission Settings", {
	refresh(frm) {
		frappe.require("/assets/slcm/js/clat_form_theme.js", () =>
			clat_form_theme(frm, "settings", {
				general_tab: ["building-2", "#920C24"],
				rules_tab: ["shield-check", "#920C24"],
				automation_tab: ["zap", "#920C24"],
				templates_tab: ["mail", "#920C24"],
			})
		);
	},
});
