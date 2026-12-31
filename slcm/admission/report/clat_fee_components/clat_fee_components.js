frappe.query_reports["CLAT Fee Components"] = {
	filters: [
		{ fieldname: "clat_programme", label: __("Programme"), fieldtype: "Link", options: "CLAT Programme" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		return data && data.bold ? `<b>${value}</b>` : value;
	},
};
