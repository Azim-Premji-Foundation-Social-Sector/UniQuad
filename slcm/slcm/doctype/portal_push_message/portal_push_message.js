// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

const AUDIENCE_DOCTYPES = {
	Programmes: "Programme",
	Batches: "SLCM Batch",
	Courses: "Course",
	"Academic Years": "Academic Year",
	Departments: "SLCM Department",
	Students: "Student Master",
	"Faculty Members": "Faculty",
	Users: "User",
};
const AUDIENCES = {
	Parent: ["All", "Programmes", "Batches", "Courses", "Academic Years", "Students", "Users"],
	Student: ["All", "Programmes", "Batches", "Courses", "Academic Years", "Students", "Users"],
	Faculty: ["All", "Departments", "Faculty Members", "Users"],
};

frappe.ui.form.on("Portal Push Message", {
	setup(frm) {
		frm.set_query("category", () => {
			const portal = (frm.doc.portal || "").toLowerCase();
			return { filters: portal ? { enabled: 1, [`for_${portal}`]: 1 } : { enabled: 1 } };
		});
	},
	refresh(frm) {
		frm.trigger("limit_audiences");
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.add_custom_button(__("Count recipients"), () =>
				frm.call("preview_recipients").then((r) =>
					frappe.msgprint(__("{0} people will get this message.", [r.message.count]))
				)
			);
		}
		if (frm.doc.docstatus === 1 && frm.doc.push_failed > 0) {
			frm.add_custom_button(__("Retry failed pushes"), () =>
				frm.call("retry_failed").then((r) => {
					frappe.show_alert({ message: __("{0} pushes will be tried again.", [r.message.count]), indicator: "blue" });
					frm.reload_doc();
				})
			);
		}
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Delivery log"), () =>
				frappe.set_route("List", "Portal Push Delivery Log", { push_message: frm.doc.name })
			);
		}
	},
	portal(frm) {
		frm.trigger("limit_audiences");
		if (frm.doc.category) frm.set_value("category", "");
	},
	limit_audiences(frm) {
		const allowed = AUDIENCES[frm.doc.portal];
		if (!allowed) return;
		frm.set_df_property("audience", "options", allowed.join("\n"));
		if (!allowed.includes(frm.doc.audience)) frm.set_value("audience", "All");
	},
	audience(frm) {
		const dt = AUDIENCE_DOCTYPES[frm.doc.audience];
		// Rows of another type no longer fit: start the list again
		const rows = (frm.doc.targets || []).filter((r) => r.target_doctype === dt);
		if (rows.length !== (frm.doc.targets || []).length) {
			frm.clear_table("targets");
			rows.forEach((r) => frm.add_child("targets", { target_doctype: r.target_doctype, target_name: r.target_name }));
			frm.refresh_field("targets");
		}
	},
});

frappe.ui.form.on("Portal Push Message Target", {
	targets_add(frm, cdt, cdn) {
		const dt = AUDIENCE_DOCTYPES[frm.doc.audience];
		if (dt) frappe.model.set_value(cdt, cdn, "target_doctype", dt);
	},
});
