// CLAT end-to-end: a new round's Programme Level and SLCM Programme come from its CLAT Programme
// (fetch_from) as soon as a programme is picked, like the desk form; they were blank ("—") before.
// Run like clat_bulk_mail_helpdesk.spec.js (needs CLAT_OFFICE_SID and two CLAT Programmes of different
// levels). Read-only: Create is never clicked.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

async function programmes(page) {
	const res = await page.request.get('/api/v2/document/CLAT Programme?fields=["name","programme_level","programme"]&filters={"enabled":1}&order_by=creation asc');
	return (await res.json()).data || [];
}

// a read-only field of the form: its label and value
const readOnly = (page, label) => page.getByText(label, { exact: true }).locator("xpath=..");

test.describe("New round fetches level and SLCM programme", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test.beforeEach(async ({ context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	});

	test("picking a programme fills Programme Level and SLCM Programme; changing it updates the level", async ({ page }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		const list = await programmes(page);
		const ug = list.find((p) => p.programme_level === "UG");
		const pg = list.find((p) => p.programme_level === "PG");
		test.skip(!ug || !pg, "needs a UG and a PG CLAT Programme");

		await page.goto("/clat-office/records/rounds/new");
		await expect(page.getByRole("heading", { name: "New Round" })).toBeVisible();
		const level = readOnly(page, "Programme Level");
		await expect(level).toContainText("—");

		const pick = async (name) => {
			await page.getByRole("combobox", { name: "Select Programme" }).click();
			// an option reads "<name> <programme name>"
			await page.getByRole("option", { name: new RegExp(`^${name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}( |$)`) }).click();
		};
		await pick(ug.name);
		await expect(level).toContainText(ug.programme_level);
		if (ug.programme) await expect(page.getByRole("combobox", { name: "Select SLCM Programme" })).toHaveValue(ug.programme);

		await pick(pg.name);
		await expect(level).toContainText(pg.programme_level);
		expect(problems).toEqual([]);
	});

	test("after a pick, opening the list again still offers every programme", async ({ page }) => {
		// 2026-12-28: the picked label became the search text, so the list shrank to that one option
		const list = await programmes(page);
		test.skip(list.length < 2, "needs two CLAT Programmes");
		const option = (name) => page.getByRole("option", { name: new RegExp(`^${name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}( |$)`) });
		await page.goto("/clat-office/records/rounds/new");
		const box = page.getByRole("combobox", { name: "Select Programme" });
		await box.click();
		await option(list[0].name).click();
		await expect(readOnly(page, "Programme Level")).toContainText(list[0].programme_level);
		await page.waitForTimeout(800); // past the search debounce (250 ms) and its reply
		await box.click();
		for (const p of list) await expect(option(p.name)).toBeVisible();
	});

	test("an existing round opens as Saved: nothing is fetched until its programme changes", async ({ page }) => {
		const res = await page.request.get('/api/v2/document/CLAT Admission Round?fields=["name"]&limit=1');
		const round = ((await res.json()).data || [])[0];
		test.skip(!round, "needs a CLAT Admission Round");
		await page.goto(`/clat-office/rounds/${encodeURIComponent(round.name)}`);
		await expect(page.getByText("Saved", { exact: true })).toBeVisible();
		await page.waitForTimeout(1000); // a stray fetch would flip it to "Not saved"
		await expect(page.getByText("Not saved", { exact: true })).toHaveCount(0);
	});
});
