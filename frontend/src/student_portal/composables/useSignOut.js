import { dialog } from "frappe-ui";
import { studentPortalApi } from "../services/studentPortal";
import { pushSignOut } from "../../shared/notifications/push";

/** "Sign out?" confirmation, then sign out and go to the student sign-in page. */
export function confirmSignOut() {
	dialog.confirm({
		title: "Sign out?",
		message: "Are you sure you want to sign out of the Student Portal?",
		confirmLabel: "Sign out",
		icon: "lucide-log-out",
		onConfirm: async () => {
			try {
				// This browser stops getting this student's notifications (shared computers)
				await pushSignOut("student");
				await studentPortalApi.logout();
			} finally {
				// /student/login stays inside the installed app (its scope)
				window.location.href = "/student/login";
			}
		},
	});
}
