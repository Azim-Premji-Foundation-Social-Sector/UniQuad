import { dialog } from "frappe-ui";
import { parentPortalApi } from "../services/parentPortal";
import { session } from "../stores/session";
import { pushSignOut } from "../../shared/notifications/push";

/** "Sign out?" confirmation, then sign out and go to the parent sign-in page. */
export function confirmSignOut() {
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
