// Shell endpoints of the Student Portal app (boot, bell, sign-out). Each area has its own service
// file (services/<area>.js); pages reach them through composables. Reads are GET, writes POST.
import { getMethod, postMethod } from "./api";

const M = "slcm.api.student_portal_app";

export const studentPortalApi = {
	boot: () => getMethod(`${M}.get_boot`),
	attention: () => getMethod(`${M}.get_attention`),
	logout: () => postMethod("logout"),
	// View as Student: back to the desk (returns the Student Master URL)
	exitView: () => postMethod("slcm.student_portal.view_as.stop"),
};
