import { dialog } from "frappe-ui";
import { parentPortalApi } from "../services/parentPortal";
import { session } from "../stores/session";
import { pushSignOut } from "../../shared/notifications/push";

/** View as Parent: end the view and go back to the student's record in the desk. The desk user
 *  stays signed in. */
export async function exitParentView() {
	let url = "/app/student-master";
	try {
		url = (await parentPortalApi.exitView()) || url;
	} finally {
		window.location.href = url;
	}
}

/** "Sign out?" confirmation, then sign out and go to the parent sign-in page. In View as Parent,
 *  signing out would sign the desk user out, so it exits the view instead. */
export function confirmSignOut() {
	if (session.viewAs) return exitParentView();
	dialog.confirm({
		title: "Sign out?",
		message: "You'll be returned to the sign-in page.",
		confirmLabel: "Sign out",
		icon: "lucide-log-out",
		onConfirm: async () => {
			try {
				// This browser stops getting this parent's notifications (shared computers)
				await pushSignOut("parent");
				await parentPortalApi.logout();
			} finally {
				// /parent stays inside the installed app (its scope); admins previewing go to /login
				window.location.href = session.isPreview ? "/login" : "/parent";
			}
		},
	});
}
