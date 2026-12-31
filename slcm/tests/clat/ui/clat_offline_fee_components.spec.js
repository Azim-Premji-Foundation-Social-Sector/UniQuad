// Office → Offline Payments → a bank transfer → "Fees covered by this payment".
// - a plain table filled in from the candidate's fee; Change shows the ticks and the amounts
// - untick / tick picks the components, a ticked one takes what is left; the amounts can be typed
// - a corrected Amount Paid is split again; Reset to automatic undoes the office's changes
// - SAVE=1: also saves a split by hand and puts the filled-in one back (writes to that transfer)
//
// Run: CLAT_OFFICE_SID=<sid of a CLAT admin> npx playwright test clat_offline_fee_components
// Needs a Pending Verification offline payment below the fee. No writes unless SAVE=1.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const DOC = "/api/v2/document/CLAT Offline Payment";

test.describe("Office → Offline payment → Fee components", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test("filled in, tick, type, corrected amount, fill in again", async ({ page, context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		const problems = [];
		page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
		page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
		const res = await page.request.get(`${DOC}?fields=["name","amount"]&filters=[["status","=","Pending Verification"]]&order_by=amount asc&limit=1`);
		const [ofp] = (await res.json()).data || [];
		test.skip(!ofp, "needs a Pending Verification offline payment");
		const stored = async () => (await (await page.request.get(`${DOC}/${ofp.name}`)).json()).data.fee_components.map((r) => [r.component, r.amount]);
		const before = await stored();
		expect(before.reduce((a, [, v]) => a + v, 0)).toBe(ofp.amount);

		await page.goto(`/clat-office/records/offline-payments/${ofp.name}`);
		const card = page.locator("section", { hasText: "Fees covered by this payment" });
		const change = () => card.getByRole("button", { name: "Change" }).click();
		const reset = () => card.getByRole("button", { name: "Reset to automatic" }).click();
		const box = (c) => card.getByRole("checkbox", { name: c });
		const amount = (c) => card.getByRole("spinbutton", { name: `${c}: amount` });
		// read-only until Change
		await expect(card.getByRole("row", { name: "Total" })).toContainText(`₹ ${ofp.amount.toLocaleString("en-IN")}`);
		await expect(card.getByRole("checkbox")).toHaveCount(0);
		await change();
		for (const [c, v] of before) {
			await expect(box(c)).toBeChecked();
			await expect(amount(c)).toHaveValue(String(v));
		}
		await expect(page.getByText("Saved", { exact: true })).toBeVisible(); // opening changes nothing

		// untick everything but the first, tick Refundable Deposit: it takes what is left, up to its fee
		for (const [c] of before) await box(c).uncheck();
		await expect(card.getByRole("alert")).toContainText("more to add");
		await box("Refundable Deposit").check();
		const deposit = Number(await amount("Refundable Deposit").inputValue());
		expect(deposit).toBeGreaterThan(0);
		await box("Tuition and Facilities Fee").check();
		await expect(amount("Tuition and Facilities Fee")).toHaveValue(String(ofp.amount - deposit));
		await expect(card.getByRole("alert")).toHaveCount(0);

		// typed amounts: the difference is shown until it adds up
		await amount("Refundable Deposit").fill(String(deposit - 1000));
		await expect(card.getByRole("alert")).toContainText("₹ 1,000 more to add");
		await box("Admission Fee").check();
		await expect(amount("Admission Fee")).toHaveValue("1000");
		await expect(card.getByRole("alert")).toHaveCount(0);

		if (process.env.SAVE) {
			await page.getByRole("button", { name: "Save", exact: true }).click();
			await expect(page.getByText("Saved", { exact: true }).first()).toBeVisible();
			expect(await stored()).toEqual([["Admission Fee", 1000], ["Tuition and Facilities Fee", ofp.amount - deposit], ["Refundable Deposit", deposit - 1000]]);
			await expect(card.getByRole("checkbox")).toHaveCount(0); // read-only again once saved
			await change();
			await reset();
			await page.getByRole("button", { name: "Save", exact: true }).click();
			await expect(page.getByRole("button", { name: "Discard" })).toHaveCount(0);
			expect(await stored()).toEqual(before);
			await change();
		} else {
			await reset();
		}
		for (const [c, v] of before) await expect(amount(c)).toHaveValue(String(v));

		// a corrected amount is split again; Discard puts everything back
		await page.getByLabel("Amount Paid").fill("30000");
		await expect(amount(before[0][0])).toHaveValue("30000");
		await expect(card.getByRole("checkbox", { checked: true })).toHaveCount(1);
		await page.getByRole("button", { name: "Discard" }).click();
		await expect(card.getByRole("checkbox")).toHaveCount(0);
		for (const [c, v] of before) await expect(card.getByRole("row", { name: c })).toContainText(`₹ ${v.toLocaleString("en-IN")}`);
		await expect(page.getByText("Saved", { exact: true }).first()).toBeVisible();
		expect(problems).toEqual([]);
	});
});
