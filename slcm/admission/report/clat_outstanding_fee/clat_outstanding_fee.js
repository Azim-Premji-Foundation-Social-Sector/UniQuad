frappe.query_reports["CLAT Outstanding Fee"] = {
	filters: [
		{ fieldname: "admission_round", label: __("Round"), fieldtype: "Link", options: "CLAT Admission Round" },
		{ fieldname: "programme_level", label: __("Programme"), fieldtype: "Select", options: "\nUG\nPG" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select",
			options: "\nProvisionally Verified\nProvisionally Accepted\nFee Pending\nForm Sent\nForm Submitted\nInterview Scheduled\nReturned for Correction\nAllotted" },
	],
};
