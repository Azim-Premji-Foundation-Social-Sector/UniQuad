// Improvement exam from the Grades page: register free, register to pay at the counter, or pay
// online (Razorpay popup / Easebuzz redirect through useCheckout). The server re-checks everything
// (published CGPA limit, setting, window, limit, the course is the student's own).
import { ref } from "vue";
import { dialog, toast } from "frappe-ui";
import { useCheckout } from "./useCheckout";
import { examsApi } from "../services/exams";
import { errorMessage, notify } from "../utils/notify";
import { rupees } from "../utils/exams";

export function useImprovementExam(reload) {
	const checkout = useCheckout();
	const row = ref(null); // { r, c } in the dialog
	const busy = ref("");

	const close = () => {
		if (!busy.value) row.value = null;
	};

	function pay(target) {
		const { r, c } = target;
		row.value = null;
		checkout.open({
			key: `${r.exam_plan}|${c.course}`,
			create: () => examsApi.improvementOrder(r.exam_plan, c.course),
			description: (order) => `Improvement Exam Fee · ${order.course_name || c.course_name}`,
			confirm: (order, resp) => examsApi.confirmImprovement(order, resp),
			cancel: (order) => order.registration_name && examsApi.cancelImprovement(order),
			fail: (order, err) => order.registration_name && examsApi.improvementFailed(order, err),
			successMessage: () => "Payment received. You are registered for the improvement exam.",
			onSettled: reload,
		});
	}

	async function register(target) {
		busy.value = "register";
		try {
			const res = await examsApi.registerImprovement(target.r.exam_plan, target.c.course);
			toast.success(res?.message || "Registered for the improvement exam.");
			row.value = null;
			reload();
		} catch (err) {
			notify.error(err, "Registration failed. Please try again.");
		} finally {
			busy.value = "";
		}
	}

	function counter(target) {
		const fee = rupees(target.c.improvement_fee);
		dialog.confirm({
			title: "Pay at counter",
			message: `Register for the improvement exam of ${target.c.course_name} now and pay ${fee} in cash at the fees counter. Your registration is confirmed once the fee is received.`,
			icon: "lucide-store",
			confirmLabel: "Confirm registration",
			onConfirm: async () => {
				busy.value = "counter";
				try {
					await examsApi.registerImprovement(target.r.exam_plan, target.c.course);
					toast.success(`Registered. Please pay ${fee} at the fees counter.`);
					row.value = null;
					reload();
				} catch (err) {
					// shown inside the confirm dialog, which stays open
					throw new Error(errorMessage(err, "Registration failed. Please try again."));
				} finally {
					busy.value = "";
				}
			},
		});
	}

	return { checkout, row, busy, close, pay, register, counter };
}
