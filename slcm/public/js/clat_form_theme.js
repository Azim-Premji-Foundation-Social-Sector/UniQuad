// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt
//
// Shared look for the CLAT admission forms (Settings, Round, Candidate): coloured tabs with icons,
// and buttons in the NLS maroon. Presentation only, scoped to those forms' pages (.clat-themed).
//
// Usage (in a form's refresh):
//   frappe.require("/assets/slcm/js/clat_form_theme.js", () =>
//       clat_form_theme(frm, "round", { __details: ["file-text", "#920C24"], schedule_tab: ["calendar", "#2563eb"] }));

(function () {
	const NLS = "#920C24";
	const NLS_DARK = "#740a1d";

	function base_styles() {
		if (document.getElementById("clat-theme-base")) return;
		$("head").append(`<style id="clat-theme-base">
			/* tabs */
			.clat-themed .form-tabs-list .nav-link[data-fieldname]{display:inline-flex;align-items:center;gap:6px;padding:10px 14px;border-radius:8px 8px 0 0}
			.clat-themed .form-tabs-list .nav-link .clat-tab-icon{display:inline-flex}
			.clat-themed .form-tabs-list .nav-link .clat-tab-icon svg{stroke:var(--clat-tab,${NLS})}
			.clat-themed .form-tabs-list .nav-link[data-fieldname]:hover{color:var(--clat-tab,${NLS})}
			.clat-themed .form-tabs-list .nav-link[data-fieldname].active{color:var(--clat-tab,${NLS});font-weight:600;
				border-bottom:2px solid var(--clat-tab,${NLS}) !important;background:color-mix(in srgb,var(--clat-tab,${NLS}) 9%,transparent)}

			/* buttons: NLS maroon. Primary = solid, the rest = maroon outline */
			.clat-themed .btn-primary,
			.clat-themed .btn-primary:focus{background:${NLS} !important;border-color:${NLS} !important;color:#fff !important;box-shadow:none}
			.clat-themed .btn-primary:hover,
			.clat-themed .btn-primary:active{background:${NLS_DARK} !important;border-color:${NLS_DARK} !important}
			.clat-themed .btn-primary:disabled{opacity:.55}
			.clat-themed .page-head .page-actions .btn-default,
			.clat-themed .page-head .custom-actions .btn,
			.clat-themed .page-head .inner-group-button > .btn,
			.clat-themed .clat-panel .btn-default{background:#fff;color:${NLS};border:1px solid color-mix(in srgb,${NLS} 35%,transparent);
				box-shadow:none;font-weight:500}
			.clat-themed .page-head .page-actions .btn-default:hover,
			.clat-themed .page-head .custom-actions .btn:hover,
			.clat-themed .page-head .inner-group-button > .btn:hover,
			.clat-themed .clat-panel .btn-default:hover{background:color-mix(in srgb,${NLS} 8%,#fff);border-color:${NLS};color:${NLS_DARK}}
			.clat-themed .page-head .inner-group-button > .btn svg,
			.clat-themed .page-head .custom-actions .btn svg{stroke:${NLS}}
			.clat-themed .clat-panel .btn-default:disabled{color:var(--text-muted);border-color:var(--border-color);background:transparent}
			/* the round's next-step cards follow the same colour */
			.clat-themed .clat-step.has{border-color:${NLS} !important;box-shadow:inset 3px 0 0 ${NLS} !important}
			[data-theme="dark"] .clat-themed .page-head .page-actions .btn-default,
			[data-theme="dark"] .clat-themed .page-head .custom-actions .btn,
			[data-theme="dark"] .clat-themed .page-head .inner-group-button > .btn,
			[data-theme="dark"] .clat-themed .clat-panel .btn-default{background:transparent;color:#f2a7b4;border-color:#a8485a}
		</style>`);
	}

	function tab_styles(key, tabs) {
		const id = `clat-theme-tabs-${key}`;
		if (document.getElementById(id)) return;
		// one colour everywhere: the NLS maroon (a colour passed per tab is ignored on purpose)
		const rules = Object.keys(tabs).map((fieldname) =>
			`.clat-themed.clat-${key} .form-tabs-list .nav-link[data-fieldname="${fieldname}"]{--clat-tab:${NLS}}`).join("\n");
		$("head").append(`<style id="${id}">${rules}</style>`);
	}

	window.clat_form_theme = function (frm, key, tabs) {
		base_styles();
		tab_styles(key, tabs);
		const $page = $(frm.page.wrapper).addClass(`clat-themed clat-${key}`);
		Object.entries(tabs).forEach(([fieldname, [icon]]) => {
			const $btn = $page.find(`.form-tabs-list .nav-link[data-fieldname="${fieldname}"]`);
			if ($btn.length && !$btn.find(".clat-tab-icon").length) {
				$btn.prepend(`<span class="clat-tab-icon">${frappe.utils.icon(icon, "sm")}</span>`);
			}
		});
	};
})();
