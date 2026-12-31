// Copyright (c) 2026, TFSS and contributors
// List view: Status indicators, quick filters, and "Convert to Student" MultiSelectDialog workflow.

function _inject_afa_list_styles() {
	if (document.getElementById("slcm-afa-list-styles")) return;
	const style = document.createElement("style");
	style.id = "slcm-afa-list-styles";
	style.textContent = `
		.slcm-afa-primary-btn:focus-visible {
			outline: 2px solid #2563eb;
			outline-offset: 2px;
		}
		.slcm-afa-banner {
			display: none;
			align-items: center;
			gap: 10px;
			padding: 10px 16px;
			border-bottom: 1px solid var(--border-color, #e2e8f0);
			font-size: 13px;
		}
		.slcm-afa-banner.is-visible { display: flex; }
		.slcm-afa-banner.is-loading { background: #eff6ff; color: #1e40af; }
		.slcm-afa-banner.is-error { background: #fef2f2; color: #991b1b; }
		.slcm-afa-banner.is-success { background: #f0fdf4; color: #166534; }
		.slcm-afa-report { padding: 4px 2px; }
		.slcm-afa-metrics {
			display: grid;
			grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
			gap: 12px;
			margin-bottom: 18px;
		}
		.slcm-afa-metric-card {
			padding: 14px 12px;
			border-radius: 10px;
			border: 1px solid var(--border-color, #e2e8f0);
			text-align: center;
		}
		.slcm-afa-metric-card--success { background: #f0fdf4; border-color: #bbf7d0; color: #166534; }
		.slcm-afa-metric-card--skipped { background: #fefce8; border-color: #fef08a; color: #854d0e; }
		.slcm-afa-metric-card--error { background: #fef2f2; border-color: #fecaca; color: #991b1b; }
		.slcm-afa-metric-card--neutral { background: var(--subtle-fg, #f8fafc); border-color: var(--border-color, #e2e8f0); color: var(--text-muted, #64748b); }
		.slcm-afa-metric-num {
			margin: 0;
			font-size: 26px;
			font-weight: 700;
			line-height: 1.2;
			font-variant-numeric: tabular-nums;
		}
		.slcm-afa-metric-label {
			margin-top: 4px;
			font-size: 11px;
			font-weight: 700;
			letter-spacing: 0.05em;
			text-transform: uppercase;
		}
		.slcm-afa-section-title {
			margin: 14px 0 8px;
			font-size: 13px;
			font-weight: 600;
			color: var(--heading-color, #1e293b);
			display: flex;
			align-items: center;
			justify-content: space-between;
		}
		.slcm-afa-table-wrap {
			max-height: 220px;
			overflow-y: auto;
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 8px;
			background: var(--card-bg, #ffffff);
		}
		.slcm-afa-table {
			width: 100%;
			margin: 0;
			border-collapse: collapse;
			font-size: 12.5px;
		}
		.slcm-afa-table thead th {
			position: sticky;
			top: 0;
			z-index: 1;
			background: var(--subtle-fg, #f8fafc);
			color: var(--text-muted, #475569);
			font-weight: 600;
			text-align: left;
			padding: 8px 12px;
			border-bottom: 1px solid var(--border-color, #e2e8f0);
		}
		.slcm-afa-table tbody td {
			padding: 8px 12px;
			border-bottom: 1px solid var(--border-color, #f1f5f9);
			vertical-align: top;
			word-break: break-word;
		}
		.slcm-afa-table tbody tr:last-child td { border-bottom: none; }
		.slcm-afa-empty-note {
			padding: 14px;
			border-radius: 8px;
			border: 1px dashed var(--border-color, #cbd5e1);
			background: var(--subtle-fg, #f8fafc);
			color: var(--text-muted, #64748b);
			text-align: center;
			font-size: 13px;
		}
	`;
	document.head.appendChild(style);
}

function _build_afa_table(title, count, rows, reasonKey, toneColor) {
	const esc = frappe.utils.escape_html;
	return `
		<section class="slcm-afa-section" aria-label="${esc(title)}">
			<div class="slcm-afa-section-title">
				<span>${esc(title)}</span>
				<span class="badge" style="background:${toneColor}1a;color:${toneColor};font-weight:600;">${count}</span>
			</div>
			<div class="slcm-afa-table-wrap">
				<table class="slcm-afa-table" aria-label="${esc(title)}">
					<thead>
						<tr>
							<th scope="col" style="width:36%;">${__("Assignment")}</th>
							<th scope="col">${__("Details")}</th>
						</tr>
					</thead>
					<tbody>
						${rows.map((row) => {
							const id = row.assignment || row.applicant || "";
							const link = row.assignment
								? `<a href="/app/applicant-fee-assignment/${encodeURIComponent(row.assignment)}" style="font-weight:600;">${esc(id)}</a>`
								: `<strong>${esc(id)}</strong>`;
							const msgText = row[reasonKey] || row.error || row.reason || "";
							return `<tr>
								<td>${link}</td>
								<td style="color:${toneColor};">${esc(msgText)}</td>
							</tr>`;
						}).join("")}
					</tbody>
				</table>
			</div>
		</section>
	`;
}

frappe.listview_settings["Applicant Fee Assignment"] = {
	add_fields: ["status", "fee_type", "final_payable_amount", "paid_amount", "outstanding_amount"],

	get_indicator: function (doc) {
		const map = {
			"Assigned": [__("Assigned"), "blue", "status,=,Assigned"],
			"Partially Paid": [__("Partially Paid (Due)"), "orange", "status,=,Partially Paid"],
			"Paid": [__("Paid"), "green", "status,=,Paid"],
			"Converted": [__("Converted"), "purple", "status,=,Converted"],
			"Cancelled": [__("Cancelled"), "red", "status,=,Cancelled"],
			"Withdrawn": [__("Withdrawn"), "gray", "status,=,Withdrawn"],
		};
		return map[doc.status] || [__(doc.status || "Draft"), "gray", "status,=," + (doc.status || "")];
	},

	formatters: {
		outstanding_amount: function (val) {
			const num = flt(val || 0);
			if (num > 0) {
				return `<span style="color:#c2410c;font-weight:600;font-variant-numeric:tabular-nums;">${format_currency(num)}</span>`;
			}
			return `<span class="text-muted" style="font-variant-numeric:tabular-nums;">${format_currency(0)}</span>`;
		},
	},

	onload: function (listview) {
		_inject_afa_list_styles();

		const $parent = listview.$result ? listview.$result.parent() : $(listview.page.main);
		const $banner = $(`<div class="slcm-afa-banner" role="status" aria-live="polite"></div>`);
		if ($parent && $parent.length && !$parent.find(".slcm-afa-banner").length) {
			$parent.prepend($banner);
		}

		const setBanner = (type, html) => {
			$banner.removeClass("is-visible is-loading is-error is-success");
			if (!type) return;
			$banner.addClass(`is-visible is-${type}`).html(html);
		};

		frappe.realtime.on("bulk_convert_to_student_progress", function (data) {
			if (frappe.get_route_str() === "List/Applicant Fee Assignment") {
				frappe.show_progress(__("Converting to Student"), data.progress, data.total, data.message || "");
				setBanner("loading", `<span>${frappe.utils.escape_html(data.message || __("Converting selected assignments..."))} (${cint(data.progress)}/${cint(data.total)})</span>`);
			}
		});
		frappe.realtime.on("bulk_convert_to_student_done", function (data) {
			if (frappe.get_route_str() === "List/Applicant Fee Assignment") {
				frappe.hide_progress();
				const s = data.success != null ? data.success : 0;
				const e = data.errors != null ? data.errors : 0;
				frappe.show_alert({
					message: __("Student conversion finished: {0} succeeded, {1} failed.", [s, e]),
					indicator: e ? "orange" : "green",
				});
				setBanner(e ? "error" : "success", `<span>${__("Student conversion finished: {0} succeeded, {1} failed.", [s, e])}</span>`);
				listview.refresh();
			}
		});

		const student_btn = listview.page.add_inner_button(__("Convert to Student"), function () {
			new frappe.ui.form.MultiSelectDialog({
				doctype: "Applicant Fee Assignment",
				target: listview,
				title: __("Select Assignments to Convert to Student"),
				primary_action_label: __("Convert Selected"),
				add_filters_group: 1,
				// Eligible: submitted Admission Fee with Partially Paid or Paid only
				get_query: function () {
					return {
						filters: {
							docstatus: 1,
							fee_type: "Admission Fee",
							status: ["in", ["Partially Paid", "Paid"]],
						},
					};
				},
				columns: ["name", "applicant", "applicant_name", "program", "status", "outstanding_amount"],
				setters: {
					applicant: "",
					program: "",
				},
				action: function (selections) {
					if (!selections || selections.length === 0) {
						frappe.msgprint({
							title: __("Selection Required"),
							message: __("Please select at least one assignment to convert."),
							indicator: "orange",
						});
						return;
					}
					this.dialog.hide();

					student_btn.prop("disabled", true).attr("aria-busy", "true");
					setBanner("loading", `<span>${__("Converting {0} assignment(s) to Student Master...", [selections.length])}</span>`);
					frappe.dom.freeze(__("Converting selected assignments..."));

					frappe.call({
						method: "slcm.admission.doctype.applicant_fee_assignment.applicant_fee_assignment.bulk_convert_to_student",
						args: { assignments: selections },
						callback: function (r) {
							frappe.dom.unfreeze();
							student_btn.prop("disabled", false).removeAttr("aria-busy");
							if (r.exc) {
								setBanner("error", `<span>${__("Conversion failed. Please verify the selected assignments and try again.")}</span>`);
								frappe.msgprint({
									title: __("Conversion Error"),
									indicator: "red",
									message: __("An error occurred while converting the selected assignments. Please check Error Log or try fewer records."),
								});
								return;
							}
							const msg = r.message || {};
							if (msg.queued) {
								setBanner("loading", `<span>${frappe.utils.escape_html(msg.message)}</span>`);
								frappe.msgprint({
									title: __("Queued in Background"),
									message: frappe.utils.escape_html(msg.message),
									indicator: "blue",
								});
								listview.refresh();
								return;
							}
							if (msg.message && !msg.success && !msg.errors) {
								setBanner("error", `<span>${frappe.utils.escape_html(msg.message)}</span>`);
								frappe.msgprint({
									title: __("Cannot Convert"),
									message: frappe.utils.escape_html(msg.message),
									indicator: "orange",
								});
								listview.refresh();
								return;
							}

							const success_list = msg.success || [];
							const skipped_list = msg.skipped || [];
							const error_list = msg.errors || [];
							const success_count = success_list.length;
							const skipped_count = skipped_list.length;
							const error_count = error_list.length;

							setBanner(
								error_count > 0 ? "error" : "success",
								`<span>${__("Conversion complete: {0} converted, {1} skipped, {2} failed.", [success_count, skipped_count, error_count])}</span>`
							);

							let reportHtml = `
								<div class="slcm-afa-report" role="region" aria-label="${__("Conversion Summary Report")}">
									<div class="slcm-afa-metrics">
										<div class="slcm-afa-metric-card slcm-afa-metric-card--success">
											<div class="slcm-afa-metric-num">${success_count}</div>
											<div class="slcm-afa-metric-label">${__("Converted")}</div>
										</div>
										<div class="slcm-afa-metric-card slcm-afa-metric-card--skipped">
											<div class="slcm-afa-metric-num">${skipped_count}</div>
											<div class="slcm-afa-metric-label">${__("Skipped")}</div>
										</div>
										<div class="slcm-afa-metric-card ${error_count > 0 ? "slcm-afa-metric-card--error" : "slcm-afa-metric-card--neutral"}">
											<div class="slcm-afa-metric-num">${error_count}</div>
											<div class="slcm-afa-metric-label">${__("Failed")}</div>
										</div>
									</div>
							`;

							if (success_count === 0 && skipped_count === 0 && error_count === 0) {
								reportHtml += `<div class="slcm-afa-empty-note">${__("No eligible assignments were processed.")}</div>`;
							}
							if (skipped_count > 0) {
								reportHtml += _build_afa_table(
									__("Skipped Candidates (Already converted or missing requirements)"),
									skipped_count,
									skipped_list,
									"reason",
									"#a16207"
								);
							}
							if (error_count > 0) {
								reportHtml += _build_afa_table(
									__("Conversion Failures"),
									error_count,
									error_list,
									"error",
									"#b91c1c"
								);
							}
							reportHtml += `</div>`;

							frappe.msgprint({
								title: __("Convert to Student Report"),
								message: reportHtml,
								wide: true,
								indicator: error_count === 0 && skipped_count === 0 ? "green" : (error_count > 0 ? "red" : "orange"),
								primary_action: {
									label: __("Open Student Master"),
									action() {
										frappe.hide_msgprint();
										frappe.set_route("List", "Student Master");
									},
								},
							});
							listview.refresh();
						},
						error: function () {
							frappe.dom.unfreeze();
							student_btn.prop("disabled", false).removeAttr("aria-busy");
							setBanner("error", `<span>${__("Network or server error during student conversion.")}</span>`);
							listview.refresh();
						},
					});
				},
			});
		});

		student_btn
			.addClass("slcm-afa-primary-btn")
			.attr("aria-label", __("Bulk convert eligible fee assignments to Student Master"))
			.css({
				"background-color": "#1a3c6e",
				"color": "#ffffff",
				"border-color": "#1a3c6e",
				"font-weight": "600",
			});
	},
};
