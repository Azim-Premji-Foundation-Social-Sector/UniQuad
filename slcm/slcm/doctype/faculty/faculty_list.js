// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

frappe.listview_settings["Faculty"] = {
	onload(listview) {
		// Action → Upload / Export Faculty Profile Image (public/js/profile_images/)
		slcm.profile_images.add_buttons(listview, __("Action"));
	},
};
