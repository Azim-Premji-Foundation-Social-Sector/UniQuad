// Razorpay Checkout, loaded only when the candidate pays.
export function loadRazorpay() {
	return new Promise((resolve, reject) => {
		if (window.Razorpay) return resolve(window.Razorpay);
		const script = document.createElement("script");
		script.src = "https://checkout.razorpay.com/v1/checkout.js";
		script.onload = () => resolve(window.Razorpay);
		script.onerror = () => reject(new Error("Could not load the payment window. Check your connection."));
		document.head.append(script);
	});
}
