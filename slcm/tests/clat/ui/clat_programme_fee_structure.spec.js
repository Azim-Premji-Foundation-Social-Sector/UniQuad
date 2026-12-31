// Office → Programmes → a programme: the Fee Structure is edited in the table itself and its changes
// open from the "Fee Structure log" button (a popup).
// - typing an amount in a cell updates that row's Net Tuition, Total Fee and Net Fee Payable at once
// - two rows with the same Category Group and Allotted Category are flagged before saving
// - Discard puts the table back; nothing is saved
// - the log popup lists saved changes (or says there are none)
// - CLAT_OFFICE_SID_RESTRICTED (optional): a user who cannot edit programmes sees no inputs
//
// Run: CLAT_OFFICE_SID=<sid of a CLAT admin> [CLAT_OFFICE_SID_RESTRICTED=<sid>] npx playwright test clat_programme_fee_structure
// No writes.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const SID_RESTRICTED = process.env.CLAT_OFFICE_SID_RESTRICTED || "";
const PROGRAMME = process.env.CLAT_PROGRAMME || "BA LLB";
const inr = (v) => "₹ " + Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

// the cells' dropdowns are frappe-ui Selects (a combobox and a list of options), "—" being no value
async function pick(page, label, option) {
	await page.getByRole("combobox", { name: label }).click();
	await page.getByRole("option", { name: option, exact: true }).click();
	await expect(page.getByRole("combobox", { name: label })).toContainText(option);
}

test.describe("Office → Programme → Fee Structure", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test("edit in the table: totals follow, duplicates flagged, Discard; log popup", async ({ page, context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		const problems = watch(page);
		const res = await page.request.get(`/api/v2/document/CLAT Programme/${encodeURIComponent(PROGRAMME)}`);
		const rows = (await res.json()).data?.fee_structure || [];
		test.skip(!rows.length, "the programme has no fee rows");
		const first = rows[0];
		await page.goto(`/clat-office/records/programmes/${encodeURIComponent(PROGRAMME)}`);

		const tuition = page.getByLabel("Tuition and Facilities Fee, row 1");
		await expect(tuition).toBeEditable();
		const row1 = page.getByRole("row").filter({ has: tuition });
		await tuition.fill(String(first.tuition_fee + 1000));
		await expect(row1).toContainText(inr(first.total_fee + 1000));
		await expect(row1).toContainText(inr(first.net_payable + 1000));
		await expect(row1).toContainText(inr(Math.max(first.net_tuition_fee + 1000, 0)));
		await expect(page.getByText("Not saved", { exact: true })).toBeVisible();

		if (rows.length > 1) {
			// row 2 made a copy of row 1's category and seat: flagged
			await pick(page, "Category Group, row 2", first.fee_category);
			await pick(page, "Allotted Category, row 2", first.allotted_category || "—");
			await expect(page.getByRole("alert").filter({ hasText: "have the same Category Group and Allotted Category" })).toBeVisible();
		}
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-programme-fee-inline.png"), fullPage: true });

		await page.getByRole("button", { name: "Discard" }).click(); // nothing saved
		await expect(page.getByLabel("Tuition and Facilities Fee, row 1")).toHaveValue(String(first.tuition_fee));
		await expect(page.getByText("Saved", { exact: true })).toBeVisible();

		// the log: a button in the save bar opens it
		await page.getByRole("button", { name: "Fee Structure log" }).click();
		const dialog = page.getByRole("dialog");
		await expect(dialog.getByText("Fee Structure log", { exact: true })).toBeVisible();
		await expect(dialog.getByText(/Changed|Added|Removed|recalculated|No changes yet/).first()).toBeVisible();
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-programme-fee-log.png") });
		expect(problems).toEqual([]);
	});

	test("a user who cannot edit programmes sees the table without inputs", async ({ page, context, baseURL }) => {
		test.skip(!SID_RESTRICTED, "set CLAT_OFFICE_SID_RESTRICTED");
		await context.addCookies([{ name: "sid", value: SID_RESTRICTED, url: baseURL }]);
		const problems = watch(page);
		const res = await page.request.get(`/api/v2/document/CLAT Programme/${encodeURIComponent(PROGRAMME)}`);
		test.skip(!res.ok(), "the user cannot read the programme");
		await page.goto(`/clat-office/records/programmes/${encodeURIComponent(PROGRAMME)}`);
		await expect(page.getByText("Fee Structure", { exact: true }).first()).toBeVisible();
		await expect(page.getByLabel("Tuition and Facilities Fee, row 1")).toHaveCount(0);
		await expect(page.getByRole("button", { name: "Add row" })).toHaveCount(0);
		expect(problems).toEqual([]);
	});
});
