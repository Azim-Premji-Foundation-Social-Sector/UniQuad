frappe.query_reports["CLAT Interview Schedule"] = {
	filters: [
		{ fieldname: "admission_round", label: __("Round"), fieldtype: "Link", options: "CLAT Admission Round", reqd: 1 },
		{ fieldname: "slot_date", label: __("Date"), fieldtype: "Date" },
	],
	tree: true,
	name_field: "label",
	parent_field: "",
	initial_depth: 1,
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (data.is_slot && column.fieldname === "label") return `<b>${value}</b>`;
		if (column.fieldname === "details_ok" || column.fieldname === "mailed") {
			const raw = data[column.fieldname] || "";
			const bad = raw === __("Not sent") || raw === __("Different link") || / differ$/.test(raw);
			const good = raw === __("Yes") || raw === __("All match");
			if (bad) return `<span style="color:#b42318">${value}</span>`;
			if (good) return `<span style="color:#067647">${value}</span>`;
		}
		return value;
	},
};
