// Attendance page endpoints (slcm/api/faculty_portal.py, attendance region). Every one checks on
// the server that the session belongs to one of the signed-in faculty member's classes.
import { useCall } from "frappe-ui";
import { getMethod, method, postMethod } from "./api";

const M = "slcm.api.faculty_portal.";

export const attendanceApi = {
	// reads (call during setup)
	page: () => useCall({ url: method(M + "get_attendance_page"), immediate: true }),
	condonation: () => useCall({ url: method(M + "get_condonation_requests"), immediate: false }),

	// imperative (event handlers)
	roster: (session) => getMethod(M + "get_session_students", { session_name: session }),
	participation: (session) => getMethod(M + "get_class_participation", { session_name: session }),
	history: (record) => getMethod(M + "get_attendance_history", { attendance_record: record }),

	// writes
	save: (session, attendance, participation) =>
		postMethod(M + "save_attendance", {
			session_name: session,
			attendance: JSON.stringify(attendance),
			participation: participation ? JSON.stringify(participation) : "",
		}),
	activateRfid: (session) => postMethod(M + "activate_session_rfid", { session_name: session }),
	recommend: (name, recommendation, remarks) =>
		postMethod(M + "save_condonation_recommendation", { doc_name: name, recommendation, remarks }),
};
