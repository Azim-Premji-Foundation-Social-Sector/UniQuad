// Paying fees from the Parent Portal: the same server calls and rules as the old Fees page.
// Each charge's gateway is fixed by the server: an order comes back either as a Razorpay order
// (opened in Razorpay's popup) or as an Easebuzz hosted checkout (window.SlcmGateway redirects,
// from /assets/slcm/js/portal_payment_gateway.js, shared with the student portal).
import { reactive } from "vue";
import { gatewayApi, paymentApi } from "../services/parentPortal";
import { session } from "../stores/session";
import { errorMessage, notify } from "../utils/notify";

const RAZORPAY_JS = "https://checkout.razorpay.com/v1/checkout.js";
let razorpayLoading = null;

function loadRazorpay() {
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
 * @param {() => object} fees  the Fees page data ({ student, payer })
 * @param {() => void} onSettled  refresh the page's data after a payment ends
 */
export function usePayment(fees, onSettled) {
	// busy: "" | invoice name | "demands" — one payment at a time; overlay: blocking message
	const state = reactive({ busy: "", overlay: "" });

	const student = () => fees().student;
	const done = () => {
		state.busy = "";
		state.overlay = "";
	};

	function checkoutOptions(order, description, handlers) {
		const payer = fees().payer || {};
		return {
			key: order.key_id,
			amount: order.amount,
			currency: order.currency || "INR",
			name: session.settings.portal_title || "Fee payment",
			description,
			order_id: order.order_id,
			prefill: {
				name: order.payer_name || payer.name || "",
				email: order.payer_email || payer.email || "",
				contact: order.payer_phone || payer.phone || "",
			},
			theme: { color: /^#[0-9a-f]{6}$/i.test(session.settings.primary_color || "") ? session.settings.primary_color : "#920c24" },
			modal: { confirm_close: true, ondismiss: handlers.dismiss },
			handler: handlers.success,
		};
	}

	/** Easebuzz-collected charge: leave for the hosted checkout (the page stays busy meanwhile). */
	function viaHostedCheckout(order) {
		if (!gateway()?.isRedirect(order)) return false;
		state.overlay = "Redirecting to secure payment…";
		gateway().redirect(order);
		return true;
	}

	function confirmed(res, fallback) {
		if (res?.status === "already_paid") {
			if (res.duplicate) notify.warning("These fees were already paid by another payment. Your payment will be refunded by the Finance Office.", { duration: 10000 });
			else notify.info("This is already fully paid.");
		} else {
			notify.success(fallback(res));
		}
	}

	// ── One programme fee invoice ──────────────────────────────────────────────
	async function payInvoice(invoice) {
		if (state.busy || session.isPreview) return;
		state.busy = invoice;
		state.overlay = "Preparing payment…";
		try {
			const order = await paymentApi.createInvoiceOrder(student(), invoice);
			if (viaHostedCheckout(order)) return;
			if (!order?.order_id) throw new Error("Could not start the payment. Please try again.");
			await loadRazorpay();
			state.overlay = "";
			const rzp = new window.Razorpay(
				checkoutOptions(order, `Fee payment, invoice ${invoice} (paid by parent/guardian)`, {
					dismiss: () => {
						done();
						notify.info("Payment was cancelled. The fee status is unchanged.");
						paymentApi.cancelInvoice(student(), invoice, order).catch(() => {});
					},
					success: async (resp) => {
						state.overlay = "Confirming payment…";
						try {
							const res = await paymentApi.confirmInvoice(student(), invoice, order, resp);
							confirmed(res, () => "Payment successful. The fee record is updated.");
							done();
							onSettled();
						} catch (err) {
							// The payment may already be captured: keep Pay disabled until the page refreshes
							state.overlay = "";
							notify.warning(errorMessage(err, "Payment captured, but confirmation is pending. Refresh in a few minutes."), { duration: 10000 });
						}
					},
				}),
			);
			rzp.on("payment.failed", (r) => {
				const err = { code: r.error?.code || "", description: r.error?.description || "", payment_id: r.error?.metadata?.payment_id || "" };
				done();
				notify.error(err.description || "Payment was not completed.");
				paymentApi.failInvoice(student(), invoice, order, err).catch(() => {});
				paymentApi.syncInvoice(student(), invoice, order, err.payment_id).catch(() => {}).finally(onSettled);
			});
			rzp.open();
		} catch (err) {
			done();
			notify.error(err, "Something went wrong. Please try again.");
		}
	}

	// ── Pay All: every unpaid Fee Demand in one order ─────────────────────────────
	async function payDemands(names, gatewayName = "") {
		if ((state.busy && state.busy !== "demands") || session.isPreview || !names.length) return;
		state.busy = "demands";
		state.overlay = "Creating payment order…";
		try {
			const order = await paymentApi.createDemandsOrder(student(), names, gatewayName);
			// Charges collected through different gateways: pay one part at a time
			if (gateway()?.isSplit(order)) {
				state.overlay = "";
				gateway().chooseSplit(
					order,
					(g) => payDemands(g.demand_names, g.gateway).catch(() => {}),
					() => done(),
				);
				state.busy = "";
				return;
			}
			if (viaHostedCheckout(order)) return;
			if (!order?.order_id) throw new Error("Could not create the payment order. Please try again.");
			const demandNames = order.demand_names || names;
			await loadRazorpay();
			state.overlay = "";
			let failed = false;
			const rzp = new window.Razorpay(
				checkoutOptions(order, order.components || `${demandNames.length} fee(s), paid by parent/guardian`, {
					dismiss: () => {
						if (failed) return; // payment.failed already handled it
						done();
						notify.info("Payment was cancelled. No charges applied.");
						paymentApi.cancelDemands(student(), demandNames, order).catch(() => {});
					},
					success: async (resp) => {
						state.overlay = "Confirming payment…";
						try {
							const res = await paymentApi.confirmDemands(student(), demandNames, order, resp);
							confirmed(res, (r) => `Payment successful${r?.formatted_total ? `: ${r.formatted_total}` : ""}.`);
							done();
							onSettled();
						} catch (err) {
							state.overlay = "";
							notify.warning(errorMessage(err, "Payment captured, but confirmation is pending. Refresh in a few minutes."), { duration: 10000 });
						}
					},
				}),
			);
			rzp.on("payment.failed", (r) => {
				failed = true;
				const err = { code: r.error?.code || "", description: r.error?.description || "Payment was not completed.", payment_id: r.error?.metadata?.payment_id || "" };
				done();
				notify.error(err.description);
				paymentApi.failDemands(student(), demandNames, order, err).catch(() => {}).finally(onSettled);
			});
			rzp.open();
		} catch (err) {
			done();
			notify.error(err, "Could not create the payment order.");
		}
	}

	// ── Back from the Easebuzz hosted checkout (?payment_ref=) ───────────────────
	async function reportReturn(ref) {
		notify.info("Checking your payment…");
		for (let tries = 0; tries < 5; tries++) {
			let r;
			try {
				r = await gatewayApi.paymentResult(ref);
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
						? `Some of these fees were already paid. ${r.formatted_refund} of your payment will be refunded by the Finance Office.`
						: `These fees were already paid. Your payment of ${r.formatted_amount} will be refunded by the Finance Office.`,
					{ duration: Infinity },
				);
			else if (r.status === "received")
				notify.warning(`Payment of ${r.formatted_amount} received${r.payment_id ? ` (Ref: ${r.payment_id})` : ""}. It will show as paid shortly. Please do not pay again.`, { duration: Infinity });
			else if (r.status === "cancelled") notify.info("Payment was cancelled. No money was taken.");
			else if (r.status === "failed") notify.error("Payment did not go through. Please try again.");
			else notify.warning("Your payment is being confirmed by the bank. This page will show it within a few minutes.", { duration: 10000 });
			onSettled();
			return;
		}
	}

	return { state, payInvoice, payDemands, reportReturn };
}
