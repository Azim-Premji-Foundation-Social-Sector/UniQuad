// Paying from the Student Portal: the shared part of every payment flow (fees, re-exam,
// improvement exam, transcript). The server fixes each charge's gateway: a "create order"
// endpoint returns either a Razorpay order (opened in Razorpay's popup) or an Easebuzz hosted
// checkout (window.SlcmGateway, /assets/slcm/js/portal_payment_gateway.js, redirects; the payer
// comes back with ?payment_ref=). Pay-all orders may come back "split" by gateway.
//
// A page keeps its own create / confirm / cancel / fail calls (the old pages' endpoints, unchanged)
// and hands them to open(); this file only drives the checkout.
import { reactive } from "vue";
import { checkoutApi } from "../services/checkout";
import { session } from "../stores/session";
import { errorMessage, notify } from "../utils/notify";

const RAZORPAY_JS = "https://checkout.razorpay.com/v1/checkout.js";
let razorpayLoading = null;

export function loadRazorpay() {
	if (window.Razorpay) return Promise.resolve();
	if (!razorpayLoading) {
		razorpayLoading = new Promise((resolve, reject) => {
			const s = document.createElement("script");
			s.src = RAZORPAY_JS;
			s.onload = () => resolve();
			s.onerror = () => {
				razorpayLoading = null;
				reject(new Error("The payment window could not load. Check your internet connection."));
			};
			document.head.appendChild(s);
		});
	}
	return razorpayLoading;
}

const gateway = () => window.SlcmGateway;

/**
 * One checkout at a time per page.
 *   state.busy     key of the charge being paid ("" when idle): disable its Pay button
 *   state.overlay  blocking message ("Preparing payment…"), "" when none
 */
export function useCheckout() {
	const state = reactive({ busy: "", overlay: "" });

	function done() {
		state.busy = "";
		state.overlay = "";
	}

	/**
	 * Start a payment.
	 * @param {object} o
	 * @param {string} o.key            what is being paid (state.busy while it runs)
	 * @param {() => Promise<object>} o.create   creates the order (Razorpay order, Easebuzz checkout or split)
	 * @param {string|((order)=>string)} o.description  shown in the Razorpay popup
	 * @param {(order, resp) => Promise<object>} o.confirm   after Razorpay success
	 * @param {(order) => Promise} [o.cancel]    popup closed without paying
	 * @param {(order, err) => Promise} [o.fail] Razorpay reported a failed attempt
	 * @param {(res) => string} [o.successMessage]
	 * @param {(order, choose) => void} [o.onSplit] pay-all split: call choose(group) per group
	 * @param {() => void} o.onSettled  refresh the page's data
	 */
	async function open(o) {
		if (state.busy) return;
		state.busy = o.key;
		state.overlay = "Preparing payment…";
		let order;
		try {
			order = await o.create();
			if (gateway()?.isSplit?.(order)) {
				state.overlay = "";
				state.busy = "";
				if (o.onSplit) o.onSplit(order);
				return;
			}
			if (gateway()?.isRedirect?.(order)) {
				state.overlay = "Redirecting to secure payment…";
				gateway().redirect(order);
				return; // the page stays busy until the browser leaves
			}
			if (order?.status === "already_paid") {
				done();
				notify.info("This is already fully paid.");
				o.onSettled?.();
				return;
			}
			if (!order?.order_id) throw new Error("Could not start the payment. Please try again.");
			await loadRazorpay();
			state.overlay = "";
			let failed = false;
			const s = session.settings;
			const rzp = new window.Razorpay({
				key: order.key_id,
				amount: order.amount,
				currency: order.currency || "INR",
				name: s.portal_title || "Student Portal",
				description: typeof o.description === "function" ? o.description(order) : o.description || "",
				order_id: order.order_id,
				prefill: {
					name: order.payer_name || order.student_name || session.user.full_name || "",
					email: order.payer_email || order.student_email || session.user.email || "",
					contact: order.payer_phone || order.student_phone || "",
				},
				theme: { color: /^#[0-9a-f]{6}$/i.test(s.primary_color || "") ? s.primary_color : "#920c24" },
				modal: {
					confirm_close: true,
					ondismiss: () => {
						if (failed) return; // payment.failed already handled it
						done();
						notify.info("Payment was cancelled. Nothing was charged.");
						o.cancel?.(order)?.catch?.(() => {});
					},
				},
				handler: async (resp) => {
					state.overlay = "Confirming payment…";
					try {
						const res = await o.confirm(order, resp);
						if (res?.status === "already_paid") {
							if (res.duplicate) notify.warning("This was already paid by another payment. Your payment will be refunded by the Finance Office.", { duration: 10000 });
							else notify.info("This is already fully paid.");
						} else {
							notify.success(o.successMessage ? o.successMessage(res) : "Payment successful.");
						}
						done();
						o.onSettled?.();
					} catch (err) {
						// The money may already be captured: keep the page busy-free but warn
						done();
						notify.warning(errorMessage(err, "Payment captured, but confirmation is pending. Refresh in a few minutes."), { duration: 10000 });
						o.onSettled?.();
					}
				},
			});
			rzp.on("payment.failed", (r) => {
				failed = true;
				const err = {
					code: r.error?.code || "",
					description: r.error?.description || "Payment was not completed.",
					payment_id: r.error?.metadata?.payment_id || "",
					// Stored for the office on some failure logs (transcripts)
					reason: r.error?.reason || "",
					source: r.error?.source || "",
					step: r.error?.step || "",
				};
				done();
				notify.error(err.description);
				Promise.resolve(o.fail?.(order, err))
					.catch(() => {})
					.finally(() => o.onSettled?.());
			});
			rzp.open();
		} catch (err) {
			done();
			notify.error(err, "Something went wrong. Please try again.");
		}
	}

	/** Pay-all split by gateway: SlcmGateway's chooser; `payGroup(group)` pays one part. */
	function chooseSplit(order, payGroup) {
		gateway()?.chooseSplit?.(
			order,
			(g) => payGroup(g),
			() => done(),
		);
	}

	return { state, open, chooseSplit, done };
}

/**
 * Back from the Easebuzz hosted checkout (?payment_ref=): tell the student what happened.
 * Call once on the page the gateway returns to, then drop payment_ref from the address.
 */
export async function reportPaymentReturn(ref, onSettled) {
	notify.info("Checking your payment…");
	for (let tries = 0; tries < 5; tries++) {
		let r;
		try {
			r = await checkoutApi.paymentResult(ref);
		} catch (err) {
			notify.error(err, "Could not check the payment status.");
			return;
		}
		if (r.status === "pending" && tries < 4) {
			await new Promise((res) => setTimeout(res, 3000));
			continue;
		}
		if (r.status === "success") notify.success(`Payment of ${r.formatted_amount} received. Thank you!`);
		else if (r.status === "duplicate")
			notify.warning(
				r.refund_amount && r.refund_amount + 0.01 < r.amount
					? `Some of these charges were already paid. ${r.formatted_refund} of your payment will be refunded by the Finance Office.`
					: `This was already paid. Your payment of ${r.formatted_amount} will be refunded by the Finance Office.`,
				{ duration: Infinity },
			);
		else if (r.status === "received")
			notify.warning(`Payment of ${r.formatted_amount} received${r.payment_id ? ` (Ref: ${r.payment_id})` : ""}. It will show as paid shortly. Please do not pay again.`, { duration: Infinity });
		else if (r.status === "cancelled") notify.info("Payment was cancelled. No money was taken.");
		else if (r.status === "failed") notify.error("Payment did not go through. Please try again.");
		else notify.warning("Your payment is being confirmed by the bank. This page will show it within a few minutes.", { duration: 10000 });
		onSettled?.();
		return;
	}
}
