import { dialog } from "frappe-ui";
import { facultyPortalApi } from "../services/facultyPortal";
import { session } from "../stores/session";
import { pushSignOut } from "../../shared/notifications/push";

/** View as Faculty: end the view and go back to the faculty member's record in the desk. The
 *  desk user stays signed in. */
export async function exitFacultyView() {
	let url = "/app/faculty";
	try {
		url = (await facultyPortalApi.exitView()) || url;
	} finally {
		window.location.href = url;
	}
}

/** "Sign out?" confirmation, then sign out and go to the faculty sign-in page. In View as
 *  Faculty, signing out would sign the desk user out, so it exits the view instead. */
export function confirmSignOut() {
	if (session.viewAs) return exitFacultyView();
	dialog.confirm({
		title: "Sign out?",
		message: "Are you sure you want to sign out of the Faculty Portal?",
		confirmLabel: "Sign out",
		icon: "lucide-log-out",
		onConfirm: async () => {
			try {
				// This browser stops getting this faculty member's notifications (shared computers)
				await pushSignOut("faculty");
				await facultyPortalApi.logout();
			} finally {
				// /faculty stays inside the installed app (its scope); admins previewing go to /login
				window.location.href = session.isPreview ? "/login" : "/faculty";
			}
		},
	});
}
