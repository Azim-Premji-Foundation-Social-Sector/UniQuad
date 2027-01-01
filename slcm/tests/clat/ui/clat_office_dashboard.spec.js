// CLAT office app, Dashboard (2026-12-29): KPI strip, Needs attention (statuses by who acts next), the
// admission pipeline (each stage with its statuses) and the Rounds table (stage bar, To verify, Fee due,
// Admitted, Total; the shared data table, headings that stay in view; cards on phones). Every number links to the Candidates list with the same filters; the Round picker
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
// the Round filter's button, not the sort button of the Round column
const roundFilter = (page) => page.locator('[data-slot="trigger"]').and(page.getByRole("button", { name: "Round", exact: true }));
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
		// Office to-do = every status where the office acts next; same total as Needs attention
		const todo = ["Form Submitted", "Interview Scheduled", "Correction Review", "Fee Paid"].reduce((t, st) => t + (data.by_status[st] || 0), 0);
		await page.goto("/clat-office/");
		await expect(page.getByRole("heading", { name: "Admission pipeline" })).toBeVisible();

		await expect(card(page, "Candidates")).toContainText(String(data.total));
		await expect(card(page, "Office to-do")).toContainText(String(todo));
		if (verify) await expect(card(page, "Office to-do")).toContainText(`${verify} to verify`);
		if (todo) await expect(page.getByText(`${todo} waiting on the office`)).toBeVisible();
		// the header says what the page covers; the To verify hint names what the number is made of
		await expect(page.getByText(`${data.total} candidates in ${data.rounds.length} rounds`)).toBeVisible();
		await expect(card(page, "Fee received")).toContainText(`${data.fee_paid.count} of ${data.fee_paid.count + data.fee_due.count} paid`);

		// a pipeline stage opens Candidates filtered by its statuses
		await page.getByRole("link", { name: /^Verification: \d+ candidates/ }).click();
		await expect(page).toHaveURL(/\/clat-office\/candidates\?status=Form\+Submitted|status=Form%20Submitted/);
		await page.goBack();

		// Needs attention: each line shows the status count and opens that status
		const forms = data.by_status["Form Submitted"] || 0;
		const line = page.getByRole("link", { name: new RegExp(`^Forms submitted: ${forms}\\. `) });
		await expect(line).toBeVisible();
		await line.click();
		await expect(page).toHaveURL(/status=Form(\+|%20)Submitted$/);
		await page.goBack();

		// a status row shows the server count
		const enrolled = data.by_status.Enrolled || 0;
		await expect(page.getByRole("link", { name: `Enrolled: ${enrolled} candidates. Show them` })).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("Rounds table: stage bar holds Total, To verify per round, sort, search, a row opens its round, a number that round's candidates", async ({ page }) => {
		await page.setViewportSize({ width: 1440, height: 900 });
		const data = await overview(page);
		test.skip(data.rounds.length < 2, "needs two rounds with candidates");
		await page.goto("/clat-office/");
		const total = data.rounds.length;
		await expect(page.getByText(`Showing 1 to ${Math.min(10, total)} of ${total} entries`)).toBeVisible();
		// every row: the stage bar holds all its candidates, and To verify matches the server
		const byName = Object.fromEntries(data.rounds.map((r) => [r.name, r]));
		const verifyOf = (r) => (r.by_status["Form Submitted"] || 0) + (r.by_status["Interview Scheduled"] || 0);
		for (const row of await page.locator("tbody tr").all()) {
			const r = byName[(await row.locator("td").first().locator("a").first().innerText()).trim()];
			const bar = (await row.getByRole("img").getAttribute("aria-label")) || "";
			expect((bar.match(/\d+/g) || []).map(Number).reduce((a, b) => a + b, 0)).toBe(r.total);
			expect(Number(((await row.locator("td").nth(2).innerText()).match(/\d+/) || ["0"])[0])).toBe(verifyOf(r));
		}
		// sort by a heading: most candidates first
		const heading = page.getByRole("columnheader", { name: "Total" });
		await heading.getByRole("button").click();
		await heading.getByRole("button").click();
		await expect(heading).toHaveAttribute("aria-sort", "descending");
		const totals = (await page.locator("tbody tr td:last-child").allInnerTexts()).map(Number);
		expect(totals).toEqual(data.rounds.map((r) => r.total).sort((a, b) => b - a).slice(0, totals.length));

		const name = data.rounds[0].name;
		await page.getByPlaceholder("Find a round").fill(name);
		const want = data.rounds.filter((r) => r.name.toLowerCase().includes(name.toLowerCase())).length;
		await expect(page.locator("tbody tr")).toHaveCount(want);

		await page.locator("tbody tr").first().getByRole("img").click(); // anywhere on the row
		await expect(page).toHaveURL(/\/clat-office\/rounds\/./);
		await page.goBack();
		await page.getByPlaceholder("Find a round").fill(name);
		await page.getByRole("link", { name: `${name}: ${data.rounds[0].total} candidates` }).first().click();
		await expect(page).toHaveURL(/\/clat-office\/candidates\?round=/);
		expect(problems).toEqual([]);
	});

	test("Rounds table: the headings stay at the top while the page scrolls", async ({ page }) => {
		await page.setViewportSize({ width: 1440, height: 700 });
		const data = await overview(page);
		test.skip(data.rounds.length < 15, "needs a long table");
		await page.goto("/clat-office/");
		await page.getByLabel("Entries per page").selectOption("25");
		const rows = page.locator("tbody tr");
		await expect(rows).toHaveCount(Math.min(25, data.rounds.length));
		await rows.nth(8).evaluate((el) => el.scrollIntoView());
		const top = await page.locator("main").evaluate((el) => el.getBoundingClientRect().top);
		await expect.poll(() => page.locator("thead").evaluate((el) => Math.round(el.getBoundingClientRect().top))).toBe(Math.round(top));
		await expect(page.getByRole("columnheader", { name: "To verify" })).toBeInViewport();
		expect(problems).toEqual([]);
	});

	test("two rounds picked: the figures of both, and the Rounds table lists them", async ({ page }) => {
		await page.setViewportSize({ width: 1440, height: 900 });
		const data = await overview(page);
		test.skip(data.rounds.length < 2, "needs two rounds with candidates");
		const two = data.rounds.slice(0, 2);
		await page.goto("/clat-office/");
		await roundFilter(page).click();
		for (const r of two) {
			await page.getByPlaceholder("Search…").fill(r.name);
			await page.getByRole("listbox").getByRole("option").filter({ hasText: new RegExp(`^\\s*${r.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}( \\(|\\s*$)`) }).click();
		}
		await page.keyboard.press("Escape");
		await expect(card(page, "Candidates")).toContainText(String(two[0].total + two[1].total));
		await expect(page.locator("tbody tr")).toHaveCount(2);
		await card(page, "Candidates").click(); // both rounds go along
		await expect(roundFilter(page)).toHaveText("2 selected");
		await expect(page.getByText(`${two[0].total + two[1].total} candidates match these filters`)).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("picking a round refilters the page and hides the Rounds table", async ({ page }) => {
		const data = await overview(page);
		test.skip(data.rounds.length < 2, "needs two rounds with candidates");
		const round = data.rounds[0];
		await page.goto("/clat-office/");
		await roundFilter(page).click();
		await page.getByRole("listbox").getByRole("option", { name: new RegExp(`^${round.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}( \\(|$)`) }).click();
		await page.keyboard.press("Escape");
		await expect(card(page, "Candidates")).toContainText(String(round.total));
		await expect(page.getByPlaceholder("Find a round")).toHaveCount(0);
		// the stage count follows the round; empty stages share one "Empty stages" line
		const admitted = ["Fee Paid", "Admission Confirmed", "Enrolled"].reduce((t, st) => t + (round.by_status[st] || 0), 0);
		if (admitted) {
			await expect(page.getByRole("link", { name: new RegExp(`^Admitted: ${admitted} candidates`) })).toBeVisible();
			await expect(page.getByRole("link", { name: `Enrolled: ${round.by_status.Enrolled || 0} candidates. Show them` })).toBeVisible();
		} else {
			// an empty stage is only named in the "Empty stages" line, never a link
			await expect(page.getByRole("link", { name: /^Admitted: / })).toHaveCount(0);
			await expect(page.getByText("Empty stages", { exact: true })).toBeVisible();
		}
		expect(problems).toEqual([]);
	});

	test("phone: rounds as cards, no sideways table", async ({ page }) => {
				await page.setViewportSize({ width: 390, height: 844 });
		const data = await overview(page);
		test.skip(!data.rounds.length, "needs a round with candidates");
		await page.goto("/clat-office/");
		await expect(page.getByRole("heading", { name: "Admission pipeline" })).toBeVisible();
		await expect(page.locator("table")).toBeHidden();
		// the first 12 rounds (active first, then the most to verify) as cards, each with a total link
		const shown = Math.min(12, data.rounds.length);
		await expect(page.getByText(`Showing 1 to ${shown} of ${data.rounds.length} entries`)).toBeVisible();
		await expect(page.locator("ul li").getByRole("link", { name: / candidates$/ })).toHaveCount(shown);
		expect(problems).toEqual([]);
	});
});
