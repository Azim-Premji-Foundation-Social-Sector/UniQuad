// CLAT office, Payment Approval (2026-12-23): bulk actions sit above the table, as on the other office
// lists (always shown, off until something is ticked, so the table does not jump). A click anywhere
// on a row ticks it (not on its links, buttons or the UTR, which one click selects to copy).
//
// Run with CLAT_OFFICE_SID of an office user who can approve offline payments (e.g. Administrator),
// and at least one bank transfer awaiting approval. Read-only: it ticks rows, never approves.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

test.describe("Office: offline payment approval", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	let problems;
	test.beforeEach(async ({ context, baseURL, page }) => {
		problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		await page.goto("/clat-office/offline-approval");
		await page.locator("tbody tr").first().waitFor();
	});
	test.afterEach(() => expect(problems).toEqual([]));

	test("actions above the table: off until a tick, and the table does not move", async ({ page }) => {
		const reject = page.getByRole("button", { name: /^Reject/ });
		const approve = page.getByRole("button", { name: /^Approve/ }).last();
		await expect(reject).toBeDisabled();
		await expect(approve).toBeDisabled();
		const table = page.locator("table");
		expect((await approve.boundingBox()).y).toBeLessThan((await table.boundingBox()).y);

		const before = (await table.boundingBox()).y;
		await page.locator("tbody tr").first().locator("td").nth(2).click();
		await expect(page.getByRole("button", { name: "Reject 1" })).toBeEnabled();
		await expect(page.getByRole("button", { name: "Approve 1" })).toBeEnabled();
		expect((await table.boundingBox()).y).toBe(before);
		await expect(page.getByText(/^1 selected · ₹/)).toBeVisible();

		await page.getByRole("button", { name: "Clear selection" }).click();
		await expect(reject).toBeDisabled();
	});

	test("row click ticks; the UTR does not", async ({ page }) => {
		const row = page.locator("tbody tr").first();
		const box = row.locator("input[type=checkbox]");
		await row.locator("td").nth(3).click(); // the UTR
		await expect(box).not.toBeChecked();
		await row.locator("td").nth(2).click(); // Paid on
		await expect(box).toBeChecked();
		await row.locator("td").nth(2).click();
		await expect(box).not.toBeChecked();
	});

	test("the header box ticks every row shown", async ({ page }) => {
		const n = await page.locator("tbody tr").count();
		await page.locator("thead input[type=checkbox]").click();
		await expect(page.locator("tbody input[type=checkbox]:checked")).toHaveCount(n);
		await expect(page.getByRole("button", { name: `Approve ${n}` })).toBeEnabled();
		await page.locator("thead input[type=checkbox]").click();
		await expect(page.locator("tbody input[type=checkbox]:checked")).toHaveCount(0);
	});
});
