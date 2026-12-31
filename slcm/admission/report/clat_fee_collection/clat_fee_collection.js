// Same filters as the NLSAT Fee Collection Report (Finance's format), for CLAT University Fees
frappe.query_reports["CLAT Fee Collection"] = {
	filters: [
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
		{ fieldname: "date_based_on", label: __("Date Based On"), fieldtype: "Select", options: "Payment Date\nSettlement Date", default: "Payment Date" },
		{ fieldname: "admission_round", label: __("Round"), fieldtype: "Link", options: "CLAT Admission Round" },
		{ fieldname: "clat_programme", label: __("Programme"), fieldtype: "Link", options: "CLAT Programme" },
		{ fieldname: "status", label: __("Payment Status"), fieldtype: "Select", options: "\nPaid\nRequested\nFailed\nDraft\nCancelled" },
		{ fieldname: "settlement_status", label: __("Settlement Status"), fieldtype: "Select", options: "\nSettled\nProcessing\nNot settled yet\nFailed" },
	],
};
