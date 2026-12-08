// Examinations area endpoints (slcm/api/student_portal_exams.py): Exam Timetable, Assessment
// Schedule, Grades, Re-Exam, Grade Appeal; plus the existing re-exam / improvement exam
// registration, payment and receipt methods (slcm/api/student_payment.py, slcm/api/student_portal.py),
// which check on the server that the registration is the signed-in student's own.
import { useCall } from "frappe-ui";
import { fileUrl, method, postMethod } from "./api";

const M = "slcm.api.student_portal_exams.";
const PAY = "slcm.api.student_payment.";
const PORTAL = "slcm.api.student_portal.";

const read = (name) => useCall({ url: method(M + name), method: "GET" });

const confirmArgs = (order, resp) => ({
	registration_name: order.registration_name,
	integration_request: order.integration_request,
	razorpay_payment_id: resp.razorpay_payment_id,
	razorpay_order_id: resp.razorpay_order_id,
	razorpay_signature: resp.razorpay_signature,
});
const failArgs = (order, kind, err) => ({
	registration_name: order.registration_name,
	kind,
	payment_id: err.payment_id || "",
	error_description: err.description || "",
	error_code: err.code || "",
});

export const examsApi = {
	// reads (call during setup)
	examTimetable: () => read("get_exam_timetable"),
	examSchedule: () => read("get_exam_schedule"),
	results: () => read("get_results"),
	reExam: () => read("get_re_exam"),
	gradeAppeals: () => read("get_grade_appeals"),

	// grade appeal
	submitAppeal: ({ examPlan, course, appealType, reason, remarks }) =>
		postMethod(M + "submit_grade_appeal", { exam_plan: examPlan, course, appeal_type: appealType, reason, supporting_remarks: remarks }),

	// improvement exam (Grades page)
	improvementOrder: (exam_plan, course) => postMethod(PAY + "create_improvement_exam_payment_order", { exam_plan, course }),
	confirmImprovement: (order, resp) => postMethod(PAY + "confirm_improvement_exam_payment", confirmArgs(order, resp)),
	cancelImprovement: (order) => postMethod(PAY + "cancel_improvement_exam_payment", { registration_name: order.registration_name }),
	improvementFailed: (order, err) => postMethod(PAY + "mark_exam_payment_failed", failArgs(order, "improvement", err)),
	registerImprovement: (exam_plan, course) => postMethod(PORTAL + "initiate_improvement_exam_registration", { exam_plan, course }),
	improvementReceipt: (registration_name) => fileUrl(PORTAL + "download_improvement_exam_receipt", { registration_name }),

	// re-exam
	reExamOrder: (exam_plan, course) => postMethod(PAY + "create_re_exam_payment_order", { exam_plan, course }),
	confirmReExam: (order, resp) => postMethod(PAY + "confirm_re_exam_payment", confirmArgs(order, resp)),
	cancelReExam: (order) => postMethod(PAY + "cancel_re_exam_payment", { registration_name: order.registration_name }),
	reExamFailed: (order, err) => postMethod(PAY + "mark_exam_payment_failed", failArgs(order, "re_exam", err)),
	registerReExam: (exam_plan, course) => postMethod(PORTAL + "initiate_re_exam_registration", { exam_plan, course }),
	registerReExamCash: (exam_plan, course) => postMethod(PAY + "register_re_exam_for_cash", { exam_plan, course }),
	reExamReceipt: (registration_name) => fileUrl(PORTAL + "download_re_exam_receipt", { registration_name }),
};
