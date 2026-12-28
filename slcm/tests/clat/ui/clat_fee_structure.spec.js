// CLAT end-to-end: each programme (BA LLB, LLM, ...) is a CLAT Programme record with its own fee
// structure; Settings links to them; a round has no fee table of its own.
// Run like clat_bulk_mail_helpdesk.spec.js (needs CLAT_OFFICE_SID and at least one programme).
// Read-only: nothing is saved.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

async function programmes(page) {
	const res = await page.request.get('/api/v2/document/CLAT Programme?fields=["name","programme_name"]&order_by=creation asc');
	return (await res.json()).data || [];
}

test.describe("Programmes and their fee structure", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test.beforeEach(async ({ context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	});

	test("Settings → Fee Structure lists the programmes and keeps the gateway", async ({ page }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		const list = await programmes(page);
		test.skip(!list.length, "needs a CLAT Programme");
		await page.goto("/clat-office/settings");
		await page.getByRole("tab", { name: "Fee Structure" }).click();
		for (const p of list) await expect(page.getByRole("link", { name: new RegExp(p.name) })).toBeVisible();
		await expect(page.getByText("Payment Gateway", { exact: true })).toBeVisible();
		// the old per-programme tables are gone
		await expect(page.getByText(/^Fee Structure \(BA LLB\)/)).toHaveCount(0);
		await page.getByRole("link", { name: new RegExp(list[0].name) }).click();
		await expect(page).toHaveURL(new RegExp(`/clat-office/records/programmes/${encodeURIComponent(list[0].name).replace(/%20/g, "(%20| )")}`));
		expect(problems).toEqual([]);
	});

	test("The sidebar has Programmes; its list shows every programme", async ({ page }) => {
		const list = await programmes(page);
		await page.goto("/clat-office/records/programmes");
		await expect(page.getByRole("heading", { name: "Programmes" })).toBeVisible();
		for (const p of list) await expect(page.getByText(p.programme_name, { exact: true }).first()).toBeVisible();
	});

	test("A programme's fee table shows every fee column, Student Refundable Deposit included", async ({ page }) => {
		const list = await programmes(page);
		test.skip(!list.length, "needs a CLAT Programme");
		const name = list[0].name;
		await page.goto(`/clat-office/records/programmes/${encodeURIComponent(name)}`);
		const box = page.locator("div.min-w-0", { has: page.getByText(/^Fee Structure/) }).last();
		await expect(box.locator("thead th").first()).toBeVisible(); // allInnerTexts does not wait for the load
		const headers = (await box.locator("thead th").allInnerTexts()).map((t) => t.trim());
		// Finance's fee sheet, every column (none dropped by the 10-unit desk grid)
		for (const h of ["Category Group", "Allotted Category", "Admission Fee", "Tuition and Facilities Fee", "Less: Counselling Registration Fee", "Less: Confirmation Fee", "Net Tuition and Facilities Fee", "Housing Fee", "Student Refundable Deposit", "Total Fee", "Net Fee Payable to the University"])
			expect(headers).toContain(h);
		const doc = await (await page.request.get(`/api/v2/document/CLAT Programme/${encodeURIComponent(name)}`)).json();
		const fees = doc.data.fee_structure || [];
		if (fees.length) {
			expect(await box.locator("tbody tr").count()).toBe(fees.length);
			const col = headers.indexOf("Student Refundable Deposit");
			const cell = (await box.locator("tbody tr").first().locator("td").nth(col).innerText()).replace(/[^0-9.]/g, "");
			expect(Number(cell)).toBe(Number(fees[0].refundable_deposit || 0));
		}
		// the programme's own mails and links
		for (const label of ["Admission Form Mail", "Provisional Acceptance Mail", "University Fee Payment Mail", "Fee Details URL"])
			await expect(page.getByText(label, { exact: true }).first()).toBeVisible();
	});

	test("New round offers the enabled programmes and names the round after the one picked", async ({ page }) => {
		const list = (await (await page.request.get('/api/v2/document/CLAT Programme?fields=["name"]&filters=[["enabled","=",1]]&order_by=creation asc')).json()).data || [];
		test.skip(list.length < 2, "needs two enabled programmes");
		let created = false;
		await page.route("**/api/**/CLAT Admission Round**", (route) => {
			if (route.request().method() === "POST") created = true;
			return route.continue();
		});
		await page.goto("/clat-office/candidates");
		await page.getByRole("button", { name: "Import allotment list" }).click();
		await page.getByRole("button", { name: "New round" }).click();
		await expect(page.getByText(new RegExp(`Round: CLAT \\d{4} - ${list[0].name} - First List`))).toBeVisible();
		await page.getByRole("combobox", { name: "Programme *" }).click();
		for (const p of list) await expect(page.getByRole("option", { name: p.name, exact: true })).toBeVisible();
		await page.getByRole("option", { name: list[1].name, exact: true }).click();
		await expect(page.getByText(new RegExp(`Round: CLAT \\d{4} - ${list[1].name} - First List`))).toBeVisible();
		await page.getByRole("button", { name: "Cancel" }).click();
		expect(created).toBe(false); // read-only
	});

	test("A round names its programme and has no Fee Table tab", async ({ page }) => {
		const res = await page.request.get('/api/v2/document/CLAT Admission Round?limit=1&fields=["name","clat_programme"]');
		const round = (await res.json()).data[0];
		test.skip(!round, "needs a round");
		await page.goto(`/clat-office/rounds/${encodeURIComponent(round.name)}?tab=fees`);
		await expect(page.getByRole("tab", { name: "Details" })).toBeVisible();
		await expect(page.getByRole("tab", { name: "Fee Table" })).toHaveCount(0);
		await expect(page.getByText(new RegExp(`^${round.clat_programme} · CLAT`))).toBeVisible();
		const doc = await (await page.request.get(`/api/v2/document/CLAT Admission Round/${encodeURIComponent(round.name)}`)).json();
		expect(doc.data.fees).toBeUndefined();
		expect(doc.data.clat_programme).toBeTruthy();
	});
});
