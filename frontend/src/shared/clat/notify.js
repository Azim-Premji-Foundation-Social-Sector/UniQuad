// Shared by the two CLAT apps: clat_portal (candidates) and clat_office (staff).
// Readable error messages + toast shortcuts. Toasts render through <FrappeUIProvider> (App.vue).
import { toast } from "frappe-ui";

export function errorMessage(err, fallback = "Something went wrong. Please try again.") {
	if (!err) return fallback;
	if (typeof err === "string") return err;
	const first = Array.isArray(err.messages) ? err.messages.filter(Boolean)[0] : "";
	const text = String(first || err.message || "");
	// server text -> plain text (DOMParser runs no scripts and loads nothing)
	const clean = new DOMParser().parseFromString(text, "text/html").body.textContent || "";
	return clean.replace(/^frappe\.exceptions\.\w+:\s*/, "").trim() || fallback;
}

export const notify = {
	success: (message) => toast.success(message),
	info: (message) => toast.info(message),
	warning: (message) => toast.warning(message),
	error: (err, fallback) => toast.error(errorMessage(err, fallback)),
};
