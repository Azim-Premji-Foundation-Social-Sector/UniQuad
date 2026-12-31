// Office → candidate → Fees tab: the University Fee in Finance's layout (the same table as the portal's).
// - the fee table (Particulars / Amount / Amount) and the Payment table, the Fee Category Group above them
// - the Net Fee payable row matches the saved candidate; Less: Counselling follows the fee structure
// - "Edit fee by hand" turns the amounts into inputs and the totals follow as you type; Discard, nothing saved
// - Receipts and fee structure: every offline payment of the candidate, each opening its own record
// - CLAT_PORTAL_TOKEN (optional): that candidate's table is the same, row by row, in the office and on the portal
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
	const fields = '["name","fee_category_group","net_fee_payable","admission_fee","tuition_fee","housing_fee","refundable_deposit","less_counselling_fee","less_confirmation_fee","less_financial_aid","fee_set_by_hand"]';
	const filters = '[["net_fee_payable",">",0],["university_fee_status","!=","Paid"],["fee_set_by_hand","=",0]]';
	const res = await page.request.get(`/api/v2/document/CLAT Admission Candidate?fields=${fields}&filters=${filters}&limit=1&order_by=modified desc`);
	return ((await res.json()).data || [])[0];
}

// every row of the fee table as its cells' text ("" for an empty one)
const cells = (table) => table.getByRole("row").evaluateAll((rows) => rows.map((r) => [...r.cells].map((c) => c.innerText.trim())));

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
		expect((await cells(fee))[0]).toEqual(["Particulars", "Amount", "Amount"]);
		await expect(page.getByRole("table", { name: "Payment" })).toBeVisible();
		await expect(page.locator("dl", { hasText: "Fee Category Group" }).getByText(cand.fee_category_group, { exact: true })).toBeVisible();
		const net = row(page, "Net Fee payable");
		await expect(net).toContainText(inr(cand.net_fee_payable));
		await expect(row(page, "Less: Counselling Registration Fee paid to CLAT")).toContainText(`(${inr(cand.less_counselling_fee)})`);
		// the fees paid to CLAT come off the Tuition fee; the last column adds up to the total
		const clat = cand.less_counselling_fee + cand.less_confirmation_fee;
		const tuitionRows = row(page, "Tuition and Facilities fee - per annum");
		await expect(tuitionRows.nth(0)).toContainText(inr(cand.tuition_fee - clat));
		await expect(tuitionRows.nth(1)).toContainText(inr(cand.tuition_fee));
		const total = cand.admission_fee + cand.tuition_fee - clat + cand.housing_fee + cand.refundable_deposit;
		expect(total - cand.less_financial_aid).toBe(cand.net_fee_payable);
		await expect(row(page, "Total Fee payable")).toContainText(inr(total));
		const weight = (label) => page.getByRole("rowheader", { name: label, exact: true }).evaluate((el) => Number(getComputedStyle(el).fontWeight));
		expect(await weight("Total Fee payable")).toBeGreaterThanOrEqual(600);
		expect(await weight("Net Fee payable")).toBeGreaterThanOrEqual(600);
		expect(await weight("Admission Fee - one time")).toBeLessThan(600);
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-office-fee-table.png"), fullPage: true });

		// read-only until ticked; then every amount can be typed
		const before = await cells(fee);
		await expect(fee.getByRole("spinbutton")).toHaveCount(0);
		await page.getByLabel("Edit fee by hand").check();
		await expect(fee.getByRole("spinbutton")).toHaveCount(6);
		const input = (label) => fee.getByRole("spinbutton", { name: label, exact: true });
		const tuition = input("Tuition and Facilities fee - per annum");
		await expect(tuition).toHaveValue(String(cand.tuition_fee));
		await tuition.fill(String(cand.tuition_fee + 1000));
		await expect(tuitionRows.nth(0)).toContainText(inr(cand.tuition_fee - clat + 1000));
		await expect(net).toContainText(inr(cand.net_fee_payable + 1000));
		// a larger deduction lowers both; the deposit and the housing fee add to the total only
		await input("Less: Confirmation Fee paid to CLAT").fill(String(cand.less_confirmation_fee + 500));
		await expect(tuitionRows.nth(0)).toContainText(inr(cand.tuition_fee - clat + 500));
		await expect(net).toContainText(inr(cand.net_fee_payable + 500));
		await input("Housing fee - per annum").fill(String(cand.housing_fee + 200));
		await input("Refundable Deposits - one time").fill(String(cand.refundable_deposit + 300));
		await expect(tuitionRows.nth(0)).toContainText(inr(cand.tuition_fee - clat + 500));
		await expect(row(page, "Total Fee payable")).toContainText(inr(total + 1000));
		await expect(net).toContainText(inr(cand.net_fee_payable + 1000));
		await expect(page.getByText("Totals update as you type")).toBeVisible();
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-office-fee-table-edit.png"), fullPage: true });

		await page.getByRole("button", { name: "Discard" }).click(); // nothing saved
		await expect(fee.getByRole("spinbutton")).toHaveCount(0);
		expect(await cells(fee)).toEqual(before);
		expect(problems).toEqual([]);
	});

	test("offline payments are listed once and each opens its own record", async ({ page, context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		const problems = watch(page);
		const get = async (query) => (await (await page.request.get(`/api/v2/document/CLAT Offline Payment?${query}`)).json()).data || [];
		const all = await get('fields=["candidate"]&limit=200');
		// the candidate with the most transfers
		const count = {};
		for (const p of all) count[p.candidate] = (count[p.candidate] || 0) + 1;
		const cand = Object.keys(count).sort((a, b) => count[b] - count[a])[0];
		test.skip(!cand, "needs an offline payment");
		const mine = await get(`fields=["name","utr","amount"]&filters=[["candidate","=","${cand}"]]&order_by=creation desc`);
		const list = page.getByRole("list", { name: "Offline payments" });
		for (const p of mine) {
			await page.goto(`/clat-office/candidates/${cand}?tab=fees`);
			await expect(list.getByRole("listitem")).toHaveCount(mine.length);
			await expect(list).toHaveCount(1);
			const item = list.getByRole("listitem").filter({ hasText: p.utr });
			await expect(item).toContainText(inr(p.amount));
			await item.getByText(/^(Open|Check)$/).click();
			await expect(page).toHaveURL(new RegExp(`/clat-office/records/offline-payments/${p.name}$`));
			await expect(page.getByRole("heading", { name: p.name })).toBeVisible();
			await page.goBack(); // back on the Fees tab; the amount is a link too
			await item.getByRole("link", { name: `UTR ${p.utr}` }).click();
			await expect(page).toHaveURL(new RegExp(`/offline-payments/${p.name}$`));
		}
		expect(problems).toEqual([]);
	});

	test("the office and the candidate see the same table", async ({ page, context, baseURL }) => {
		const token = process.env.CLAT_PORTAL_TOKEN;
		test.skip(!token, "set CLAT_PORTAL_TOKEN");
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), token);
		await page.goto("/clat-admission/fee");
		const table = page.getByRole("table", { name: "University Fee" });
		await expect(table).toBeVisible();
		// no Housing Fee: each side says why in its own words (staff also see "Not eligible"), so only the row counts
		const read = async () => (await cells(table)).map((r) => (r.length === 2 ? [r[0]] : r));
		const portal = await read();
		const admit = (await page.locator("body").innerText()).match(/CLAT Admit Card\s+(\d+)/)[1];
		const res = await page.request.get(`/api/v2/document/CLAT Admission Candidate?fields=["name"]&filters=[["admit_card_number","=","${admit}"]]&order_by=creation desc&limit=1`);
		await page.goto(`/clat-office/candidates/${(await res.json()).data[0].name}?tab=fees`);
		await expect(table).toBeVisible();
		expect(portal.length).toBeGreaterThan(8);
		expect(await read()).toEqual(portal);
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
