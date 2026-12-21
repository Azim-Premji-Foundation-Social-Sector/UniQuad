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
				fees_tab: ["indian-rupee", "#920C24"],
				templates_tab: ["mail", "#920C24"],
			})
		);
	},
});

frappe.ui.form.on("CLAT Round Fee", {
	admission_fee: calc_fee_row, tuition_fee: calc_fee_row, housing_fee: calc_fee_row,
	refundable_deposit: calc_fee_row, counselling_registration_fee: calc_fee_row, confirmation_fee: calc_fee_row,
});

function calc_fee_row(frm, cdt, cdn) {
	const r = locals[cdt][cdn];
	const total = flt(r.admission_fee) + flt(r.tuition_fee) + flt(r.housing_fee) + flt(r.refundable_deposit);
	const paid_to_clat = flt(r.counselling_registration_fee) + flt(r.confirmation_fee);
	frappe.model.set_value(cdt, cdn, "total_fee", total);
	frappe.model.set_value(cdt, cdn, "net_tuition_fee", Math.max(flt(r.tuition_fee) - paid_to_clat, 0));
	frappe.model.set_value(cdt, cdn, "net_payable", Math.max(total - paid_to_clat, 0));
}
