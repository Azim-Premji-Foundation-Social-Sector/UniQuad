// Office → candidate → Fees tab: the University Fee as a table (as on the portal's Fee page).
// - the fee table (Component / Amount) and the Payment table, the Fee Category Group above them
// - the Net Fee Payable row matches the saved candidate; Less: Counselling follows the fee structure
// - "Edit fee by hand" turns the amounts into inputs and the totals follow as you type; Discard, nothing saved
// - CLAT_OFFICE_SID_RESTRICTED (optional): a user who cannot edit the fee sees the table without inputs
//
// Run: CLAT_OFFICE_SID=<sid of a CLAT admin> [CLAT_OFFICE_SID_RESTRICTED=<sid>] npx playwright test clat_office_fee_table
// No writes.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const SID_RESTRICTED = process.env.CLAT_OFFICE_SID_RESTRICTED || "";
const inr = (v) => "₹ " + Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

async function unpaidCandidate(page) {
	const fields = '["name","fee_category_group","net_fee_payable","tuition_fee","less_counselling_fee","fee_set_by_hand"]';
	const filters = '[["net_fee_payable",">",0],["university_fee_status","!=","Paid"],["fee_set_by_hand","=",0]]';
	const res = await page.request.get(`/api/v2/document/CLAT Admission Candidate?fields=${fields}&filters=${filters}&limit=1&order_by=modified desc`);
	return ((await res.json()).data || [])[0];
}

const row = (page, label) => page.getByRole("row").filter({ has: page.getByRole("rowheader", { name: label, exact: true }) });

test.describe("Office → Fees tab", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test("University Fee table; totals follow the amounts typed by hand", async ({ page, context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		const problems = watch(page);
		const cand = await unpaidCandidate(page);
		test.skip(!cand, "needs an unpaid candidate with a fee");
		await page.goto(`/clat-office/candidates/${cand.name}?tab=fees`);

		const fee = page.getByRole("table", { name: "University Fee" });
		await expect(fee).toBeVisible();
		await expect(fee.getByRole("columnheader", { name: "Component" })).toBeVisible();
		await expect(fee.getByRole("columnheader", { name: "Amount" })).toBeVisible();
		await expect(page.getByRole("table", { name: "Payment" })).toBeVisible();
		await expect(page.locator("dl", { hasText: "Fee Category Group" }).getByText(cand.fee_category_group, { exact: true })).toBeVisible();
		const net = row(page, "Net Fee Payable");
		await expect(net).toContainText(inr(cand.net_fee_payable));
		await expect(row(page, "Less: Counselling Registration Fee paid to CLAT")).toContainText(`(${inr(cand.less_counselling_fee)})`);
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-office-fee-table.png"), fullPage: true });

		// read-only until ticked
		await expect(page.getByLabel("Tuition and Facilities Fee")).toHaveCount(0);
		await page.getByLabel("Edit fee by hand").check();
		const tuition = page.getByLabel("Tuition and Facilities Fee");
		await expect(tuition).toBeEditable();
		await tuition.fill(String(cand.tuition_fee + 1000));
		await expect(net).toContainText(inr(cand.net_fee_payable + 1000));
		await expect(page.getByText("Totals update as you type")).toBeVisible();
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-office-fee-table-edit.png"), fullPage: true });

		await page.getByRole("button", { name: "Discard" }).click(); // nothing saved
		await expect(page.getByLabel("Tuition and Facilities Fee")).toHaveCount(0);
		await expect(net).toContainText(inr(cand.net_fee_payable));
		expect(problems).toEqual([]);
	});

	test("a user who cannot edit the fee sees the table without inputs", async ({ page, context, baseURL }) => {
		test.skip(!SID_RESTRICTED, "set CLAT_OFFICE_SID_RESTRICTED");
		await context.addCookies([{ name: "sid", value: SID_RESTRICTED, url: baseURL }]);
		const problems = watch(page);
		const cand = await unpaidCandidate(page);
		test.skip(!cand, "the user reads no unpaid candidate with a fee");
		await page.goto(`/clat-office/candidates/${cand.name}?tab=fees`);
		await expect(page.getByRole("table", { name: "University Fee" })).toBeVisible();
		await expect(page.getByRole("table", { name: "University Fee" }).getByRole("spinbutton")).toHaveCount(0);
		await expect(page.getByRole("checkbox", { name: "Edit fee by hand" })).toHaveCount(0);
		expect(problems).toEqual([]);
	});
});
