// CLAT office app, Master (rounds) filters (2026-12-28): search by round name, and Programme,
// CLAT year, Allotment list and Status pickers above the round cards. The filters stay in the address,
// so Back from a round and shared links keep them; Clear filters shows every round again.
//
// Run with CLAT_OFFICE_SID of an office user who can open Master (e.g. Administrator); needs two or
// more rounds. Read-only: it only filters the page.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

// frappe-ui selects are comboboxes: open, then click the option
async function choose(page, label, option) {
	await page.getByRole("combobox", { name: label, exact: true }).click();
	await page.getByRole("option", { name: option, exact: true }).click();
}
const cards = (page) => page.locator('a[href*="/clat-office/rounds/"]');
const counter = (page) => page.getByText(/^\d+( of \d+)? rounds$/);

test.describe("Office: Master filters", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	let problems;
	let rounds;
	test.beforeEach(async ({ context, baseURL, page }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		const res = await page.request.get(
			'/api/v2/document/CLAT Admission Round?fields=["name","clat_programme","clat_year","allotment_list","status"]&limit=200&order_by=creation desc',
		);
		rounds = (await res.json()).data || [];
	});

	test("programme, year, list and status narrow the cards and stay in the address", async ({ page }) => {
		test.skip(rounds.length < 2, "needs two rounds");
		await page.goto("/clat-office/rounds");
		await expect(counter(page)).toHaveText(`${rounds.length} rounds`);
		await expect(cards(page)).toHaveCount(rounds.length);

		const r = rounds[0];
		const want = rounds.filter(
			(x) => x.clat_programme === r.clat_programme && String(x.clat_year) === String(r.clat_year) && x.allotment_list === r.allotment_list && x.status === r.status,
		);
		await choose(page, "Programme", r.clat_programme);
		await choose(page, "CLAT year", String(r.clat_year));
		await choose(page, "Allotment list", r.allotment_list);
		await choose(page, "Status", r.status);
		await expect(cards(page)).toHaveCount(want.length);
		await expect(cards(page).getByText(r.name, { exact: true })).toBeVisible();
		await expect(page).toHaveURL(/programme=.*year=.*list=.*status=/);

		// the address brings the same filters back (Back from a round, a shared link)
		await page.reload();
		await expect(cards(page)).toHaveCount(want.length);

		await page.getByRole("button", { name: "Clear filters" }).first().click();
		await expect(cards(page)).toHaveCount(rounds.length);
		await expect(page).not.toHaveURL(/programme=/);
		expect(problems).toEqual([]);
	});

	test("search matches part of the round name; no match says so", async ({ page }) => {
		test.skip(rounds.length < 2, "needs two rounds");
		const name = rounds[0].name;
		const part = name.slice(-6).toLowerCase();
		await page.goto("/clat-office/rounds");
		await page.getByPlaceholder("Round name").fill(part);
		const want = rounds.filter((x) => x.name.toLowerCase().includes(part)).length;
		await expect(cards(page)).toHaveCount(want);
		await expect(counter(page)).toHaveText(want === rounds.length ? `${rounds.length} rounds` : `${want} of ${rounds.length} rounds`);

		await page.getByPlaceholder("Round name").fill("no round has this name zz");
		await expect(page.getByText("No rounds match these filters.")).toBeVisible();
		await expect(cards(page)).toHaveCount(0);
		expect(problems).toEqual([]);
	});
});
