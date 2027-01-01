// CLAT office app, Master (rounds) filters (2026-12-28): search by round name, and Programme,
// CLAT year, Allotment list and Status pickers above the rounds table (cards until 2026-12-31), and a
// Custom filter on any round field. The filters stay in the address,
// so Back from a round and shared links keep them; Clear filters shows every round again.
//
// Run with CLAT_OFFICE_SID of an office user who can open Master (e.g. Administrator); needs two or
// more rounds. Read-only: it only filters the page.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

// a filter's button, not the sort button of the column with the same name
const filterBox = (page, name) => page.locator('[data-slot="trigger"]').and(page.getByRole("button", { name, exact: true }));
// the filters are multi-selects: open, tick each option, close
async function choose(page, label, ...options) {
	await filterBox(page, label).click();
	for (const o of options) await page.getByRole("listbox").getByRole("option", { name: o, exact: true }).click();
	await page.keyboard.press("Escape");
	await expect(page.getByRole("listbox")).toHaveCount(0);
}
const links = (page) => page.locator('a[href*="/clat-office/rounds/"]'); // one per round on this page
const entries = (page, n) => expect(page.getByText(/^Showing .* entries$/)).toHaveText(n ? new RegExp(` of ${n} entries$`) : "Showing 0 entries");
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

	test("programme, year, list and status narrow the table and stay in the address", async ({ page }) => {
		test.skip(rounds.length < 2, "needs two rounds");
		await page.goto("/clat-office/rounds");
		await expect(counter(page)).toHaveText(`${rounds.length} rounds`);
		await entries(page, rounds.length);

		const r = rounds[0];
		const want = rounds.filter(
			(x) => x.clat_programme === r.clat_programme && String(x.clat_year) === String(r.clat_year) && x.allotment_list === r.allotment_list && x.status === r.status,
		);
		await choose(page, "Programme", r.clat_programme);
		await choose(page, "CLAT year", String(r.clat_year));
		await choose(page, "Allotment list", r.allotment_list);
		await choose(page, "Status", r.status);
		await entries(page, want.length);
		await expect(links(page).filter({ hasText: r.name }).first()).toBeVisible();
		await expect(page).toHaveURL(/programme=.*year=.*list=.*status=/);

		// the address brings the same filters back (Back from a round, a shared link)
		await page.reload();
		await entries(page, want.length);

		await page.getByRole("button", { name: "Clear filters" }).first().click();
		await entries(page, rounds.length);
		await expect(page).not.toHaveURL(/programme=/);
		expect(problems).toEqual([]);
	});

	test("several values of one filter: a round with any of them, kept in the address", async ({ page }) => {
		const programmes = [...new Set(rounds.map((r) => r.clat_programme))].filter(Boolean);
		test.skip(programmes.length < 2, "needs rounds of two programmes");
		await page.goto("/clat-office/rounds");
		const box = filterBox(page, "Programme");
		await choose(page, "Programme", programmes[0]);
		await entries(page, rounds.filter((r) => r.clat_programme === programmes[0]).length);
		await choose(page, "Programme", programmes[1]);
		const want = rounds.filter((r) => programmes.slice(0, 2).includes(r.clat_programme)).length;
		await entries(page, want);
		await expect(box).toHaveText("2 selected");
		await page.reload();
		await expect(box).toHaveText("2 selected");
		await entries(page, want);
		await choose(page, "Programme", programmes[0]); // a second click unticks it
		await entries(page, rounds.filter((r) => r.clat_programme === programmes[1]).length);
		expect(problems).toEqual([]);
	});

	test("search matches part of the round name; no match says so", async ({ page }) => {
		test.skip(rounds.length < 2, "needs two rounds");
		const name = rounds[0].name;
		const part = name.slice(-6).toLowerCase();
		await page.goto("/clat-office/rounds");
		await page.getByPlaceholder("Round name").fill(part);
		const want = rounds.filter((x) => x.name.toLowerCase().includes(part)).length;
		await entries(page, want);
		await expect(counter(page)).toHaveText(want === rounds.length ? `${rounds.length} rounds` : `${want} of ${rounds.length} rounds`);

		await page.getByPlaceholder("Round name").fill("no round has this name zz");
		await expect(page.getByText("No rounds match these filters.")).toBeVisible();
		await expect(links(page)).toHaveCount(0);
		expect(problems).toEqual([]);
	});

	test("Custom filter on any round field: the server's answer, kept in the address", async ({ page }) => {
		test.skip(rounds.length < 2, "needs two rounds");
		const word = rounds[0].name.split(" ").pop();
		const want = rounds.filter((x) => x.name.includes(word) && x.status === "Active").length;
		await page.goto(`/clat-office/rounds?q=${encodeURIComponent(word)}`);
		await page.getByRole("button", { name: "Custom filter" }).click();
		const dialog = page.getByRole("dialog", { name: "Custom filters" });
		await dialog.getByRole("combobox", { name: "Filter 1 field" }).click();
		await page.getByRole("option", { name: "Status", exact: true }).click();
		await dialog.getByRole("button", { name: "Filter 1 value" }).click();
		await page.getByRole("option", { name: "Active", exact: true }).click();
		await page.keyboard.press("Escape"); // closes the choices, not the dialog
		await dialog.getByRole("button", { name: "Apply" }).click();
		await expect(page.getByRole("button", { name: "Custom filters (1)" })).toBeVisible();
		await expect(page).toHaveURL(/cf=/);
		await entries(page, want);
		await page.reload();
		await expect(page.getByRole("button", { name: "Custom filters (1)" })).toBeVisible();
		await entries(page, want);
		expect(problems).toEqual([]);
	});

	test("grid view: cards with the same filters, ticks and paging; the choice is remembered", async ({ page }) => {
		test.skip(rounds.length < 13, "needs more than twelve rounds");
		await page.goto("/clat-office/rounds");
		const cards = page.locator("main li", { has: links(page) });
		await expect(page.locator("tbody tr")).toHaveCount(10);
		await page.locator("tbody input[type=checkbox]").first().click();
		await page.getByRole("radio", { name: "Grid" }).click();
		await expect(cards).toHaveCount(12); // full rows of three
		await expect(page.locator("main table")).toHaveCount(0);
		await expect(page.getByText("1 selected", { exact: true })).toBeVisible(); // the table's tick is kept
		await page.getByRole("button", { name: "2", exact: true }).click();
		await expect(page.getByText(/^Showing 13 to /)).toBeVisible();
		await cards.first().getByRole("checkbox").click();
		await expect(page.getByText("2 selected", { exact: true })).toBeVisible();

		await page.reload();
		await expect(cards).toHaveCount(12);
		await page.getByPlaceholder("Round name").fill(rounds[0].name);
		await expect(cards).toHaveCount(rounds.filter((x) => x.name.toLowerCase().includes(rounds[0].name.toLowerCase())).length);
		await cards.first().getByText(/candidates ·/).click(); // anywhere on the card opens the round
		await expect(page).toHaveURL(/clat-office\/rounds\/./);

		await page.goto("/clat-office/rounds");
		await page.getByRole("radio", { name: "Table" }).click();
		await expect(page.locator("tbody tr")).toHaveCount(10);
		expect(problems).toEqual([]);
	});

	test("table: 10 rows a page, page buttons, sort by Candidates", async ({ page }) => {
		test.skip(rounds.length < 11, "needs more than ten rounds");
		await page.goto("/clat-office/rounds");
		await expect(page.locator("tbody tr")).toHaveCount(10);
		const first = await links(page).first().innerText();
		await page.getByRole("button", { name: "2", exact: true }).click();
		await expect(links(page).first()).not.toHaveText(first);
		await expect(page.getByText(/^Showing 11 to /)).toBeVisible();

		const candidates = page.getByRole("columnheader", { name: "Candidates" });
		await candidates.getByRole("button").click();
		await candidates.getByRole("button").click(); // most first
		await expect(candidates).toHaveAttribute("aria-sort", "descending");
		await expect(page.getByText(/^Showing 1 to 10 /)).toBeVisible(); // back on the first page
		const shown = (await page.locator("tbody tr td:nth-child(7)").allInnerTexts()).map(Number);
		expect(shown).toEqual([...shown].sort((a, b) => b - a));

		// the choice of rows per page is remembered
		await page.getByLabel("Entries per page").selectOption("50");
		await expect(page.locator("tbody tr")).toHaveCount(Math.min(50, rounds.length));
		await page.reload();
		await expect(page.getByLabel("Entries per page")).toHaveValue("50");
		expect(problems).toEqual([]);
	});
});
