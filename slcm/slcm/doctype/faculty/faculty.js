// Copyright (c) 2025, Nishanth and contributors
// For license information, please see license.txt

frappe.ui.form.on("Faculty", {
	refresh(frm) {
		if (!frm.is_new() && frm.has_perm("write")) {
			frm.add_custom_button(__("View as Faculty"), () => fac_view_as_faculty(frm));
		}
	},
});

// View as Faculty: confirm whose portal will open, then open it in a new tab. The desk user stays
// signed in as themselves; the faculty member is not signed in or notified
// (slcm.faculty_portal.view_as).
async function fac_view_as_faculty(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("View as Faculty"),
		fields: [{ fieldtype: "HTML", fieldname: "body" }],
		primary_action_label: __("Open faculty view"),
		primary_action() {
			fac_open_view(dialog, { faculty: frm.doc.name });
		},
		secondary_action_label: __("Close"),
		secondary_action: () => dialog.hide(),
	});
	dialog.fields_dict.body.$wrapper.html(`
		<p style="margin-bottom:8px;">${__("You are going to open the Faculty Portal as this faculty member:")}</p>
		${await fac_view_card(frm)}
		<p style="margin-top:12px;color:var(--text-muted);font-size:var(--text-sm);">
			${__("It opens in a new tab. You stay signed in as yourself, and opening it notifies nobody. Anything you do there is done on their behalf; their password and personal settings can't be changed.")}
		</p>`);
	dialog.show();
}

function fac_open_view(dialog, args) {
	// Opened inside the click, so the browser doesn't block it; the URL follows once the view starts
	const tab = window.open("", "_blank");
	if (!tab) {
		frappe.msgprint(__("Your browser blocked the new tab. Allow pop-ups for this site and try again."));
		return;
	}
	dialog.hide();
	frappe
		.xcall("slcm.faculty_portal.view_as.start", args)
		.then((url) => (tab.location.href = url))
		.catch(() => tab.close());
}

async function fac_view_card(frm) {
	const doc = frm.doc;
	const department = doc.department
		? (await frappe.db.get_value("SLCM Department", doc.department, "department_name")).message?.department_name ||
		  doc.department
		: "";
	const name = [doc.first_name, doc.last_name].filter((x) => x && x.trim() && x.trim() !== ".").join(" ");
	const row = (label, value) =>
		`<div style="display:flex;gap:12px;padding:6px 0;">
			<div style="width:110px;flex-shrink:0;color:var(--text-muted);">${label}</div>
			<div style="font-weight:600;min-width:0;overflow-wrap:anywhere;">${frappe.utils.escape_html(value || "\u2014")}</div>
		</div>`;
	return `<div style="border:1px solid var(--border-color);border-radius:var(--border-radius-md);padding:6px 14px;">
		${row(__("Faculty Name"), name || doc.name)}
		${row(__("Faculty ID"), doc.faculty_id || doc.name)}
		${row(__("Department"), department)}
		${row(__("Designation"), doc.designation)}
	</div>`;
}
