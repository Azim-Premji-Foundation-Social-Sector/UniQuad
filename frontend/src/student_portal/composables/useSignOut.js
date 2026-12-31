import { dialog } from "frappe-ui";
import { studentPortalApi } from "../services/studentPortal";
import { pushSignOut } from "../../shared/notifications/push";
import { session } from "../stores/session";

/** View as Student: end the view and go back to the student's record in the desk. The desk
 *  user stays signed in. */
export async function exitStudentView() {
	let url = "/app/student-master";
	try {
		url = (await studentPortalApi.exitView()) || url;
	} finally {
		window.location.href = url;
	}
}

/** "Sign out?" confirmation, then sign out and go to the student sign-in page. In View as
 *  Student, signing out would sign the desk user out, so it exits the view instead. */
export function confirmSignOut() {
	if (session.viewAs) return exitStudentView();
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
