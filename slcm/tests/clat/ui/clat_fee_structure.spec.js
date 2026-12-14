// CLAT end-to-end: the fee structure lives in Settings (one per programme), not on the round.
// Run like clat_bulk_mail_helpdesk.spec.js (needs CLAT_OFFICE_SID and at least one round).
// Read-only: nothing is saved.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

test.describe("Settings → Fee Structure", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test.beforeEach(async ({ context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	});

	test("Settings has a Fee Structure tab with both programmes and the gateway", async ({ page }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		await page.goto("/clat-office/settings");
		await page.getByRole("tab", { name: "Fee Structure" }).click();
		await expect(page.getByText(/^Fee Structure \(BA LLB\)/)).toBeVisible();
		await expect(page.getByText(/^Fee Structure \(LLM\)/)).toBeVisible();
		await expect(page.getByText("Payment Gateway", { exact: true })).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("A round has no Fee Table tab; an old ?tab=fees link opens Details", async ({ page }) => {
		const res = await page.request.get('/api/v2/document/CLAT Admission Round?limit=1&fields=["name"]');
		const round = (await res.json()).data[0]?.name;
		test.skip(!round, "needs a round");
		await page.goto(`/clat-office/rounds/${encodeURIComponent(round)}?tab=fees`);
		await expect(page.getByRole("tab", { name: "Details" })).toBeVisible();
		await expect(page.getByRole("tab", { name: "Fee Table" })).toHaveCount(0);
		const doc = await (await page.request.get(`/api/v2/document/CLAT Admission Round/${encodeURIComponent(round)}`)).json();
		expect(doc.data.fees).toBeUndefined();
		expect(doc.data.payment_gateway).toBeUndefined();
	});
});
