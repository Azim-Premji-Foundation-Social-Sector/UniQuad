// Payment gateway endpoints shared by every payment flow (composables/useCheckout.js).
import { postMethod } from "./api";

export const checkoutApi = {
	// Outcome of an Easebuzz hosted checkout, by the ?payment_ref= it returned with
	paymentResult: (ref) => postMethod("slcm.api.easebuzz_payment.get_payment_result", { payment_ref: ref }),
};
