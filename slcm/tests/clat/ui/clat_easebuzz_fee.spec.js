// CLAT end-to-end: with CLAT Admission Settings → Payment Gateway = Easebuzz, the candidate's Pay
// button opens Easebuzz's hosted payment page (the Easebuzz TEST environment), and a return to
// /clat-admission/fee?payment_ref=… checks the payment once (the address is cleared at load).
//
// Needs: CLAT_PORTAL_TOKEN of a candidate at Fee Pending, the gateway set to Easebuzz, and Easebuzz
// Settings enabled with TEST keys. It starts a real sandbox checkout (no money moves) and pays nothing.
const { test, expect } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";

test.describe("Candidate portal → University Fee → Easebuzz", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN");

	test.beforeEach(async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
	});

	test("Pay goes to Easebuzz's payment page", async ({ page }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		await page.goto("/clat-admission/fee");
		const pay = page.getByRole("button", { name: /^Pay ₹/ });
		await expect(pay).toBeVisible();
		await pay.click();
		await page.waitForURL(/^https:\/\/(test)?pay\.easebuzz\.in\//, { timeout: 30_000 });
		expect(problems).toEqual([]);
	});

	test("back from Easebuzz: the page checks the payment once", async ({ page }) => {
		const check = page.waitForResponse((r) => r.url().includes("check_fee_payment"));
		await page.goto("/clat-admission/fee?payment_ref=TESTREF");
		expect((await check).ok()).toBeTruthy();
		await expect(page).toHaveURL(/\/clat-admission\/fee$/); // the store clears every query
		await expect(page.getByText(/No completed payment yet/)).toBeVisible();
	});
});
