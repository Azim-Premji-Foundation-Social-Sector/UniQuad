// Back from the Easebuzz hosted checkout on the Re-Exam / Grades page (?payment_ref=): report the
// outcome once, drop payment_ref from the address, then refresh the page's data.
import { onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { reportPaymentReturn } from "./useCheckout";

export function useExamPaymentReturn(onSettled) {
	const route = useRoute();
	const router = useRouter();
	onMounted(() => {
		const ref = route.query.payment_ref;
		if (!ref) return;
		const query = { ...route.query };
		delete query.payment_ref;
		router.replace({ query });
		reportPaymentReturn(String(ref), onSettled);
	});
}
