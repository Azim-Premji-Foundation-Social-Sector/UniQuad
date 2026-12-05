// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

frappe.listview_settings["CLAT Admission Candidate"] = {
	add_fields: ["status", "university_fee_status"],
	get_indicator(doc) {
		const colors = {
			"Allotted": "gray", "Form Sent": "blue", "Form Submitted": "cyan", "Interview Scheduled": "purple",
			"Documents Deficient": "orange", "Provisionally Accepted": "light-blue", "Fee Pending": "yellow",
			"Fee Paid": "green", "Admission Confirmed": "green", "Enrolled": "darkgreen",
			"Withdrawn": "gray", "Cancelled": "red", "Rejected": "red",
		};
		let label = __(doc.status);
		if (doc.status === "Fee Pending" && doc.university_fee_status === "Overdue") label = __("Fee Overdue");
		return [label, colors[doc.status] || "gray", "status,=," + doc.status];
	},
	onload(listview) {
		const actions = {
			send_form: __("Send Admission Form"),
			send_interview_mail: __("Resend Interview Mail"),
			send_fee_link: __("Send Fee Payment Link"),
			send_reporting_mail: __("Send Reporting Day Mail"),
			create_student: __("Create Student"),
		};
		Object.entries(actions).forEach(([action, label]) => {
			listview.page.add_action_item(label, () => {
				const names = listview.get_checked_items(true);
				if (!names.length) return frappe.msgprint(__("Select candidates first."));
				frappe.confirm(__("{0} for {1} candidate(s)?", [label, names.length]), () => {
					frappe.call({
						method: "slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate.bulk_action",
						args: { names, action },
						freeze: true,
					}).then((r) => {
						const m = r.message || {};
						if (m.queued) {
							frappe.msgprint(__("Running in the background for {0} candidates. You will get a notification when it is done.", [m.count]));
						} else {
							show_bulk_result(label, m);
						}
						listview.refresh();
					});
				});
			});
		});
	},
};

function show_bulk_result(label, m) {
	const failed = m.failed || [];
	const rows = failed.map((f) => `<li><b>${frappe.utils.escape_html(f.name)}</b>: ${frappe.utils.escape_html(f.error)}</li>`).join("");
	frappe.msgprint({
		title: label,
		indicator: failed.length ? "orange" : "green",
		message: __("Done for {0}.", [m.done || 0]) + (rows ? `<br>${__("Not done")}:<ul>${rows}</ul>` : ""),
	});
}
