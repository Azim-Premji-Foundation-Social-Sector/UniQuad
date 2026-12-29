// CLAT office app, Dashboard (2026-12-29): four KPI cards, the admission pipeline (each stage with its
// statuses) and the Rounds table (all six stages add up to Total; first 10 with Show all; cards below
// desktop width). Every number links to the Candidates list with the same filters; the Round picker
// refilters the page.
//
// Run with CLAT_OFFICE_SID of an office user who can open the dashboard (e.g. Administrator); needs
// candidates in two or more rounds. Read-only.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

async function overview(page, round = "") {
	const res = await page.request.get(`/api/method/slcm.admission.clat.office.get_overview?admission_round=${encodeURIComponent(round)}`);
	return (await res.json()).message;
}
const card = (page, label) => page.getByRole("link", { name: new RegExp(`^${label}: `) });

test.describe("Office: Dashboard", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	let problems;
	test.beforeEach(async ({ context, baseURL, page }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
	});

	test("KPIs, pipeline and status counts match the server; links carry the filters", async ({ page }) => {
		const data = await overview(page);
		const verify = (data.by_status["Form Submitted"] || 0) + (data.by_status["Interview Scheduled"] || 0);
		await page.goto("/clat-office/");
		await expect(page.getByRole("heading", { name: "Admission pipeline" })).toBeVisible();

		await expect(card(page, "Candidates")).toContainText(String(data.total));
		await expect(card(page, "To verify")).toContainText(String(verify));
		// the header says what the page covers; the To verify hint names what the number is made of
		await expect(page.getByText(`${data.total} candidates in ${data.rounds.length} rounds`)).toBeVisible();
		if (data.by_status["Form Submitted"]) await expect(card(page, "To verify")).toContainText(`${data.by_status["Form Submitted"]} form`);
		await expect(card(page, "Fee received")).toContainText(`${data.fee_paid.count} of ${data.fee_paid.count + data.fee_due.count} paid`);

		// a pipeline stage opens Candidates filtered by its statuses
		await page.getByRole("link", { name: /^Verification: \d+ candidates/ }).click();
		await expect(page).toHaveURL(/\/clat-office\/candidates\?status=Form\+Submitted|status=Form%20Submitted/);
		await page.goBack();

		// a bar segment opens its stage too
		const admitted = ["Fee Paid", "Admission Confirmed", "Enrolled"].reduce((t, st) => t + (data.by_status[st] || 0), 0);
		if (admitted) {
			await page.getByRole("link", { name: new RegExp(`^Admitted: ${admitted} \\(\\d+%\\)\\. Show them`) }).click();
			await expect(page).toHaveURL(/status=Fee(\+|%20)Paid/);
			await page.goBack();
		}

		// a status row shows the server count
		const enrolled = data.by_status.Enrolled || 0;
		await expect(page.getByRole("link", { name: `Enrolled: ${enrolled} candidates. Show them` })).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("Rounds table: stages add up to Total, Show all, search, a number opens that round's candidates", async ({ page }) => {
		await page.setViewportSize({ width: 1440, height: 900 });
		const data = await overview(page);
		test.skip(data.rounds.length < 2, "needs two rounds with candidates");
		await page.goto("/clat-office/");
		const shown = Math.min(10, data.rounds.length);
		await expect(page.getByText(`Showing ${shown} of ${data.rounds.length} rounds`)).toBeVisible();
		// every row: the six stage cells add up to the Total cell
		for (const row of await page.locator("tbody tr").all()) {
			const cells = (await row.locator("td").allInnerTexts()).slice(1).map((t) => Number((t.match(/\d+/g) || ["0"]).pop())); // an empty cell shows "–" (screen readers hear 0)
			const total = cells.pop();
			expect(cells.reduce((a, b) => a + b, 0)).toBe(total);
		}
		if (data.rounds.length > 10) {
			await page.getByRole("button", { name: `Show all ${data.rounds.length}` }).click();
			await expect(page.locator("tbody tr")).toHaveCount(data.rounds.length);
		}

		const name = data.rounds[0].name;
		await page.getByPlaceholder("Find a round").fill(name);
		const want = data.rounds.filter((r) => r.name.toLowerCase().includes(name.toLowerCase())).length;
		await expect(page.locator("tbody tr")).toHaveCount(want);

		await page.getByRole("link", { name: `${name}: ${data.rounds[0].total} candidates` }).first().click();
		await expect(page).toHaveURL(/\/clat-office\/candidates\?round=/);
		expect(problems).toEqual([]);
	});

	test("picking a round refilters the page and hides the Rounds table", async ({ page }) => {
		const data = await overview(page);
		test.skip(data.rounds.length < 2, "needs two rounds with candidates");
		const round = data.rounds[0];
		await page.goto("/clat-office/");
		await page.getByRole("combobox").filter({ hasText: "All rounds" }).first().click();
		await page.getByRole("option", { name: new RegExp(`^${round.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}( \\(|$)`) }).click();
		await expect(card(page, "Candidates")).toContainText(String(round.total));
		await expect(page.getByPlaceholder("Find a round")).toHaveCount(0);
		// the stage count follows the round; an empty stage shows one "No candidates" line instead of zero rows
		const admitted = ["Fee Paid", "Admission Confirmed", "Enrolled"].reduce((t, st) => t + (round.by_status[st] || 0), 0);
		await expect(page.getByRole("link", { name: new RegExp(`^Admitted: ${admitted} candidates`) })).toBeVisible();
		if (admitted) await expect(page.getByRole("link", { name: `Enrolled: ${round.by_status.Enrolled || 0} candidates. Show them` })).toBeVisible();
		else await expect(page.getByRole("link", { name: /^Enrolled: / })).toHaveCount(0);
		expect(problems).toEqual([]);
	});

	test("phone: rounds as cards, no sideways table", async ({ page }) => {
		// (tablet widths use the same cards, two per row)
		await page.setViewportSize({ width: 390, height: 844 });
		const data = await overview(page);
		test.skip(!data.rounds.length, "needs a round with candidates");
		await page.goto("/clat-office/");
		await expect(page.getByRole("heading", { name: "Admission pipeline" })).toBeVisible();
		await expect(page.locator("table")).toBeHidden();
		// the first 10 rounds (active first, then the largest) as cards, each with a total link
		await expect(page.getByText(`Showing ${Math.min(10, data.rounds.length)} of ${data.rounds.length} rounds`)).toBeVisible();
		await expect(page.locator("ul li").getByRole("link", { name: / candidates$/ })).toHaveCount(Math.min(10, data.rounds.length));
		expect(problems).toEqual([]);
	});
});
