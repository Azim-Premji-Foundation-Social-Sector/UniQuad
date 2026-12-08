// Re-Exam page actions: pay online (Razorpay popup / Easebuzz redirect via useCheckout), register
// for the counter (cash), or register free. The server re-checks eligibility, window and blocks.
import { ref } from "vue";
import { dialog, toast } from "frappe-ui";
import { useCheckout } from "./useCheckout";
import { examsApi } from "../services/exams";
import { errorMessage } from "../utils/notify";
import { rupees } from "../utils/exams";

export const keyOf = (fc) => `${fc.exam_plan}|${fc.course}`;

export function useReExam(reload) {
	const checkout = useCheckout();
	const busy = ref(""); // key of the course being registered

	function pay(fc) {
		checkout.open({
			key: keyOf(fc),
			create: () => examsApi.reExamOrder(fc.exam_plan, fc.course),
			description: (order) => `Re-Exam Fee · ${order.course_name || fc.course_name}`,
			confirm: (order, resp) => examsApi.confirmReExam(order, resp),
			cancel: (order) => order.registration_name && examsApi.cancelReExam(order),
			fail: (order, err) => order.registration_name && examsApi.reExamFailed(order, err),
			successMessage: () => "Re-examination registration confirmed. Your payment has been received.",
			onSettled: reload,
		});
	}

	function counter(fc) {
		const fee = rupees(fc.re_exam_fee, { decimals: 0 });
		dialog.confirm({
			title: "Pay at counter",
			message: `${fc.course_name}: amount due ${fee}, cash only. Your registration is recorded now; please visit the Admin / Accounts Office with the exact cash amount. Your re-examination slot is reserved only after the cash is received and confirmed by the administration.`,
			icon: "lucide-store",
			confirmLabel: "Confirm registration",
			onConfirm: async () => {
				busy.value = keyOf(fc);
				try {
					const res = await examsApi.registerReExamCash(fc.exam_plan, fc.course);
					if (res?.status === "already_registered") toast.info("Your registration is already on record. Please visit the Accounts Office to complete the cash payment.");
					else toast.success(`Your slot has been reserved. Please visit the Accounts Office with ${fee} in cash to finalise your payment.`);
					reload();
				} catch (err) {
					throw new Error(errorMessage(err, "Could not complete registration. Please try again."));
				} finally {
					busy.value = "";
				}
			},
		});
	}

	function register(fc) {
		dialog.confirm({
			title: "Register for re-examination?",
			message: `Register for the re-examination of "${fc.course_name}"? This course has no fee.`,
			icon: "lucide-user-check",
			confirmLabel: "Register",
			onConfirm: async () => {
				busy.value = keyOf(fc);
				try {
					const res = await examsApi.registerReExam(fc.exam_plan, fc.course);
					toast.success(res?.message || "You have been registered for the re-examination.");
					reload();
				} catch (err) {
					throw new Error(errorMessage(err, "Could not complete registration. Please try again."));
				} finally {
					busy.value = "";
				}
			},
		});
	}

	return { checkout, busy, pay, counter, register };
}
