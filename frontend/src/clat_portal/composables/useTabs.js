// The portal's steps (tabs): which ones the candidate sees, their badges, and the one to open
// first. The same rules as the old portal; the server decides what is open (editable, fee.can_pay ...).
import { computed } from "vue";
import { portal } from "../stores/portal";
import { fmtShort } from "../../shared/clat/format";

/** Route path segment per tab key. */
export const TAB_PATHS = {
	overview: "overview", form: "form", documents: "documents", submit: "submit", interview: "interview",
	fee: "fee", reporting: "reporting", xii: "class-xii", undertakings: "undertakings", requests: "change-requests", helpdesk: "helpdesk",
};

const fixedDoc = (d) => d.uploaded && d.verification_status !== "Returned for Correction";

export function tabList(s) {
	if (!s) return [];
	const p = s.profile;
	const req = s.documents.filter((d) => d.is_mandatory);
	const up = req.filter((d) => d.uploaded).length;
	const toFix = s.documents.filter((d) => d.sent_back && !fixedDoc(d)).length;
	const unds = s.undertakings || [];
	const open = (u) => u.status === "Pending" || u.status === "Returned";
	return [
		{ key: "overview", label: "Overview", icon: "lucide-layout-dashboard" },
		{ key: "form", label: "Application Form", icon: "lucide-file-text", badge: p.form_submitted_on ? "✓" : null },
		{
			key: "documents", label: "Documents", icon: "lucide-folder-open",
			badge: s.corrections_only ? (toFix ? `${toFix} to fix` : "✓") : `${up}/${req.length}`,
			attention: s.corrections_only && toFix > 0,
		},
		s.editable ? { key: "submit", label: s.corrections_only ? "Submit Corrected Documents" : "Submit", icon: "lucide-send" } : null,
		s.interview || ["Allotted", "Form Sent", "Form Submitted", "Returned for Correction"].includes(p.status)
			? { key: "interview", label: "Interview", icon: "lucide-video", badge: s.interview ? fmtShort(s.interview.date) : null, attention: !!s.interview }
			: null,
		s.fee
			? { key: "fee", label: "Fee", icon: "lucide-indian-rupee", badge: s.fee.status === "Paid" ? "Paid" : s.fee.can_pay ? "Due" : null, attention: s.fee.can_pay }
			: null,
		s.reporting
			? {
					key: "reporting", label: "Reporting", icon: "lucide-map-pin",
					badge: s.reporting.reported_on ? "✓" : s.reporting.date ? fmtShort(s.reporting.date) : null,
					attention: !s.reporting.reported_on && !!s.reporting.date,
				}
			: null,
		s.xii_upload_open
			? { key: "xii", label: "Class XII", icon: "lucide-graduation-cap", badge: s.xii_uploaded ? "✓" : "Due", attention: !s.xii_uploaded }
			: null,
		unds.length
			? {
					key: "undertakings", label: "Undertakings", icon: "lucide-signature",
					badge: `${unds.filter((u) => !open(u)).length}/${unds.length}`,
					attention: unds.some((u) => u.mandatory && open(u)),
				}
			: null,
		// asking to change a field given by the Consortium (greyed out on the form)
		s.field_changes?.fields.length || s.field_changes?.requests.length
			? {
					key: "requests", label: "Change requests", icon: "lucide-file-pen-line",
					badge: s.field_changes.requests.filter((r) => r.status === "Pending").length ? "Pending" : null,
				}
			: null,
		{ key: "helpdesk", label: "Helpdesk", icon: "lucide-messages-square" },
	].filter(Boolean);
}

export function defaultTab(s) {
	if (!s) return "overview";
	if (s.corrections_only) return "documents";
	if (s.fee?.can_pay) return "fee";
	if (s.xii_upload_open && !s.xii_uploaded) return "xii";
	if (s.editable && !s.profile.form_submitted_on) return "form";
	return "overview";
}

export const tabRoute = (key) => ({ name: key });

export function useTabs() {
	const tabs = computed(() => tabList(portal.state));
	return { tabs, tabRoute };
}
