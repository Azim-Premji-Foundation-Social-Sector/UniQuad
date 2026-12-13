frappe.query_reports["CLAT Offline Payments"] = {
	filters: [
		{ fieldname: "from_date", label: __("Payment From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Payment To"), fieldtype: "Date" },
		{ fieldname: "admission_round", label: __("Round"), fieldtype: "Link", options: "CLAT Admission Round" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nPending Verification\nAccepted\nRejected" },
	],
};
