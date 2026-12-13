// Academics area endpoints (slcm/api/student_portal_academics.py): Courses, Attendance, Enrollment,
// Leave Requests. Every one of them works on the signed-in student only. Reads are GET, writes POST.
import { useCall } from "frappe-ui";
import { getMethod, method, postMethod } from "./api";

const M = "slcm.api.student_portal_academics.";

const read = (name) => useCall({ url: method(M + name), method: "GET" });

export const academicsApi = {
	// reads (call during setup)
	courses: () => read("get_courses"),
	attendance: () => read("get_attendance"),
	enrollment: () => read("get_enrollment"),
	leaveRequests: () => read("get_leave_requests"),

	// imperative (event handlers)
	attendanceMonth: (month) => getMethod(M + "get_attendance_month", { month }),
	submitLeaveRequest: ({ fromDate, toDate, reason }) =>
		postMethod(M + "submit_leave_request", { from_date: fromDate, to_date: toDate, reason }),
};
