// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

frappe.provide("slcm.classes");

frappe.listview_settings["Classes"] = {
	onload(listview) {
		if (frappe.model.can_create("Time Table")) {
			listview.page.add_inner_button(
				__("Combine Class"),
				() => slcm.classes.open_combine_class(listview.get_checked_items(true), listview),
				__("Action")
			);
			listview.page.add_inner_button(
				__("Time Table Creation"),
				() => new slcm.classes.BulkTimeTableDialog(listview.get_checked_items(true)).show(),
				__("Action")
			);
			slcm.classes.inject_btt_style();
		}
		if (frappe.model.can_get_report("Classes")) {
			listview.page.add_inner_button(
				__("Student Changes Report"),
				() => frappe.set_route("query-report", "Class Student Changes"),
				__("Action")
			);
		}
	},
};
