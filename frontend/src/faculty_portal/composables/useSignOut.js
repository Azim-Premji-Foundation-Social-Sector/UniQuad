import { dialog } from "frappe-ui";
import { facultyPortalApi } from "../services/facultyPortal";
import { session } from "../stores/session";

/** "Sign out?" confirmation, then sign out and go to the faculty sign-in page. */
export function confirmSignOut() {
	dialog.confirm({
		title: "Sign out?",
		message: "Are you sure you want to sign out of the Faculty Portal?",
		confirmLabel: "Sign out",
		icon: "lucide-log-out",
		onConfirm: async () => {
			try {
				await facultyPortalApi.logout();
			} finally {
				// /faculty stays inside the installed app (its scope); admins previewing go to /login
				window.location.href = session.isPreview ? "/login" : "/faculty";
			}
		},
	});
}
