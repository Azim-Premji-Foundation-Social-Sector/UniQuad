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

	test("The fee table shows every fee column, Student Refundable Deposit included", async ({ page }) => {
		await page.goto("/clat-office/settings");
		await page.getByRole("tab", { name: "Fee Structure" }).click();
		const ug = page.locator("div.min-w-0", { has: page.getByText(/^Fee Structure \(BA LLB\)/) }).last();
		const headers = (await ug.locator("thead th").allInnerTexts()).map((t) => t.trim());
		for (const h of ["Category Group", "Admission Fee", "Tuition and Facilities Fee", "Housing Fee", "Student Refundable Deposit", "Total Fee", "Less: Counselling Registration Fee", "Less: Confirmation Fee", "Net Fee Payable to the University"])
			expect(headers).toContain(h);
		// Each row shows its deposit value under that column
		const rows = await ug.locator("tbody tr").count();
		const doc = await (await page.request.get("/api/v2/document/CLAT Admission Settings/CLAT Admission Settings")).json();
		const fees = doc.data.fee_structure_ug || [];
		if (fees.length) {
			expect(rows).toBe(fees.length);
			const col = headers.indexOf("Student Refundable Deposit");
			const cell = (await ug.locator("tbody tr").first().locator("td").nth(col).innerText()).replace(/[^0-9.]/g, "");
			expect(Number(cell)).toBe(Number(fees[0].refundable_deposit || 0));
		}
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
