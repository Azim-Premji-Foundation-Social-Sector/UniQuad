// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

// After an active Holiday, Weekly Off, Exam or Event is saved, the classes
// already scheduled on its dates are listed in a frappe-ui dialog
// (frontend/src/calendar_impact), to reschedule, cancel or delete them.
// "Check Time Table" opens the same check again.

const CALENDAR_IMPACT_API = "slcm.slcm.doctype.institutional_calendar.session_impact";
const CALENDAR_IMPACT_TYPES = ["Holiday", "Weekly Off", "Exam", "Event"];

frappe.ui.form.on("Institutional Calendar", {
	refresh(frm) {
		if (!frm.is_new() && calendar_impact_applies(frm) && frappe.model.can_read("Time Table")) {
			frm.add_custom_button(__("Check Time Table"), () => check_calendar_impact(frm, true));
		}
	},

	after_save(frm) {
		if (calendar_impact_applies(frm) && frappe.model.can_read("Time Table")) {
			check_calendar_impact(frm, false);
		}
	},
});

function calendar_impact_applies(frm) {
	return frm.doc.status === "Active" && CALENDAR_IMPACT_TYPES.includes(frm.doc.entry_type);
}

/** manual: opened from the button, so also say when there is nothing to change. */
async function check_calendar_impact(frm, manual) {
	let data;
	try {
		const r = await frappe.call({
			method: `${CALENDAR_IMPACT_API}.get_calendar_impact`,
			type: "GET",
			args: { entry: frm.doc.name },
			freeze: manual,
			freeze_message: __("Checking the Time Table…"),
		});
		data = r.message;
	} catch (e) {
		return; // frappe.call has shown the error
	}
	if (!data?.sessions?.length) {
		if (manual) frappe.show_alert({ message: __("No classes are scheduled on these dates."), indicator: "green" });
		return;
	}
	if (!data.assets) {
		frappe.msgprint(__("The Time Table check is not built. Run `bench build --app slcm`."));
		return;
	}
	try {
		data.assets.css.forEach(calendar_impact_stylesheet);
		const module = await import(data.assets.js);
		module.open({
			api: CALENDAR_IMPACT_API,
			data,
			onClose: (changed) => {
				if (changed) {
					frappe.show_alert({ message: __("{0} class(es) changed in the Time Table.", [changed]), indicator: "green" });
				}
			},
		});
	} catch (e) {
		console.error(e);
		frappe.msgprint(__("Could not open the Time Table check."));
	}
}

function calendar_impact_stylesheet(href) {
	// Shared with the Time Table page, which turns its sheets off on other pages
	let link = document.querySelector(`link[data-slcm-href="${href}"]`);
	if (!link) {
		link = document.createElement("link");
		link.rel = "stylesheet";
		link.href = href;
		link.dataset.slcmHref = href;
		document.head.appendChild(link);
	}
	link.disabled = false;
}
