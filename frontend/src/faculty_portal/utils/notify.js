// Readable error messages + toast shortcuts. Toasts render through <FrappeUIProvider> (App.vue).
import { toast } from "frappe-ui";

/**
 * Best human-readable message from anything thrown by useCall (FrappeResponseError),
 * the services' fetch helpers (Error with `messages`), a plain Error, or a string.
 */
export function errorMessage(err, fallback = "Something went wrong. Please try again.") {
	if (!err) return fallback;
	if (typeof err === "string") return err;
	const first = Array.isArray(err.messages) ? err.messages.filter(Boolean)[0] : "";
	const text = String(first || err.message || "");
	// Strip any HTML the server put in the message, and Frappe's "X: " exception prefix
	const clean = text.replace(/<[^>]*>/g, "").replace(/^frappe\.exceptions\.\w+:\s*/, "").trim();
	return clean || fallback;
}

/** True when the session has ended (signed out elsewhere / expired): the fix is to sign in again. */
export function isSignedOut(err) {
	if (!err) return false;
	const type = err.exc_type || err.excType || "";
	return err.status === 401 || type === "AuthenticationError" || type === "SessionExpired" || /session expired|sign in again/i.test(errorMessage(err, ""));
}

export const notify = {
	success: (message, options) => toast.success(message, options),
	info: (message, options) => toast.info(message, options),
	warning: (message, options) => toast.warning(message, options),
	error: (err, fallback) => toast.error(errorMessage(err, fallback)),
};
