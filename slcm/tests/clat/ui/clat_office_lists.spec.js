// CLAT office app, lists (2026-12-31): every menu shows its own records (Undertakings used to keep the
// Programmes rows until a refresh), rows can be ticked on every list, ticked bank transfers open
// ticked on Payment Approval, and the buttons are in the brand colour.
//
// Run with CLAT_OFFICE_SID of an office user who sees the whole menu (e.g. Administrator).
// Read-only: it ticks rows and exports, it never approves, edits or deletes.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const menu = (page, name) => page.getByRole("link", { name, exact: true }).first();
const list = async (page, doctype, params = "") =>
	(await (await page.request.get(`/api/v2/document/${encodeURIComponent(doctype)}?fields=["name"]&limit=100${params}`)).json()).data || [];

test.describe("Office: lists", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	let problems;
	test.beforeEach(async ({ context, baseURL, page }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		page.on("response", (r) => r.status() >= 400 && r.url().includes("/api/") && problems.push(`HTTP ${r.status()} ${r.url()}`));
	});

	test("from one list to the next: each menu shows its own columns and records", async ({ page }) => {
		const undertakings = await list(page, "CLAT Undertaking");
		test.skip(!undertakings.length, "needs an undertaking");
		await page.goto("/clat-office/records/programmes");
		await expect(page.getByRole("columnheader", { name: "Short Name" })).toBeVisible();

		await menu(page, "Undertakings").click();
		await expect(page.getByRole("columnheader", { name: "Undertaking", exact: true })).toBeVisible();
		await expect(page.getByRole("columnheader", { name: "Short Name" })).toHaveCount(0);
		await expect(page.getByText(new RegExp(`of ${undertakings.length} entries$`))).toBeVisible();

		await menu(page, "Mail Templates").click();
		await expect(page.locator("tbody tr a").first()).toHaveText(/^CLAT - /);
		await menu(page, "Programmes").click();
		await expect(page.getByRole("columnheader", { name: "Short Name" })).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("the clicked menu item is marked before its page has loaded", async ({ page }) => {
		await page.addInitScript(() => (window.requestIdleCallback = () => 0)); // pages load on the click
		await page.goto("/clat-office/candidates");
		await expect(page.locator("tbody tr").first()).toBeVisible();
		let release;
		const held = new Promise((r) => (release = r));
		await page.route(/\/assets\/shared-.*\.js/, async (r) => {
			await held;
			await r.continue();
		});
		await menu(page, "Helpdesk").click();
		await expect(menu(page, "Helpdesk")).toHaveAttribute("aria-current", "page");
		await expect(page.getByRole("progressbar", { name: "Loading the page" })).toHaveCount(1);
		release();
		await expect(page.getByRole("heading", { name: "Helpdesk", exact: true })).toBeVisible();
		await expect(page.getByRole("progressbar", { name: "Loading the page" })).toHaveCount(0);
	});

	test("back on a list: its rows show at once, before the server answers", async ({ page }) => {
		await page.goto("/clat-office/records/programmes");
		await expect(page.locator("tbody tr").first()).toContainText(/\w/);
		const row = await page.locator("tbody tr").first().innerText();
		await menu(page, "Reports").click();
		await expect(page.getByRole("heading", { name: "Reports", exact: true })).toBeVisible();
		await page.route(/\/api\/v2\/document\/CLAT(%20| )Programme/, () => {}); // never answers
		await menu(page, "Programmes").click();
		await expect(page.locator("tbody tr").first()).toHaveText(row, { useInnerText: true }); // not a loading row
	});

	test("tick rows across pages, export them, open one", async ({ page }) => {
		const all = await list(page, "CLAT Offline Payment");
		test.skip(all.length < 11, "needs more than ten offline payments");
		await page.goto("/clat-office/records/offline-payments");
		await page.locator("tbody input[type=checkbox]").first().click();
		await page.getByRole("button", { name: "2", exact: true }).click();
		await expect(page.getByText(/^Showing 11 to /)).toBeVisible();
		await page.locator("tbody input[type=checkbox]").first().click();
		await expect(page.getByText("2 selected", { exact: true })).toBeVisible(); // page 1's tick is kept
		await expect(page).toHaveURL(/records\/offline-payments$/); // a tick does not open the row

		const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Export selected" }).click()]);
		expect(file.suggestedFilename()).toBe("offline-payments-selected.csv");
		const csv = require("fs").readFileSync(await file.path(), "utf8");
		expect(new Set(csv.match(/CLAT-OFP-\d+/g)).size).toBe(2);

		await page.getByRole("button", { name: "Clear selection" }).click();
		await expect(page.getByText(/ selected$/)).toHaveCount(0);
		await page.locator("tbody tr").first().locator("td").nth(4).click();
		await expect(page).toHaveURL(/records\/offline-payments\/CLAT-OFP-/);
		expect(problems).toEqual([]);
	});

	test("ticked transfers open ticked on Payment Approval", async ({ page }) => {
		const waiting = await list(page, "CLAT Offline Payment", '&filters=[["status","=","Pending Verification"]]');
		test.skip(!waiting.length, "needs a transfer awaiting approval");
		await page.goto("/clat-office/records/offline-payments");
		await page.getByLabel("Status", { exact: true }).click();
		await page.getByRole("option", { name: "Pending Verification", exact: true }).click();
		await page.keyboard.press("Escape");
		await expect(page.getByText(new RegExp(`of ${waiting.length} entries$`))).toBeVisible();
		await page.locator("tbody input[type=checkbox]").first().click();
		await page.getByRole("link", { name: "Approve or reject" }).click();
		await expect(page.getByText(/^1 selected/)).toBeVisible();
		await expect(page.locator("tbody input[type=checkbox]:checked")).toHaveCount(1);
		await expect(page).toHaveURL(/offline-approval$/); // the ticks are not kept in the address
	});

	test("Helpdesk: a click anywhere on the row opens the ticket, not on its tick box or the candidate", async ({ page, context }) => {
		await context.route(/\/helpdesk\/tickets\//, (r) => r.fulfill({ contentType: "text/html", body: "ticket" })); // the address is enough
		await page.goto("/clat-office/helpdesk?tab=all");
		const row = page.locator("tbody tr").filter({ has: page.locator('a[href^="/helpdesk/tickets/"]') }).filter({ has: page.locator('a[href*="/candidates/"]') }).first();
		await expect(page.locator("tbody tr").first()).toContainText(/\w/);
		test.skip(!(await row.count()), "needs a ticket from a candidate");
		const ticket = await row.locator('a[href^="/helpdesk/tickets/"]').first().getAttribute("href");

		for (const td of [row.locator("td").nth(-3), row.locator("td").last()]) { // Status, Last updated
			const [tab] = await Promise.all([context.waitForEvent("page", { timeout: 5000 }), td.click({ position: { x: 4, y: 4 } })]);
			await expect(tab).toHaveURL(new RegExp(`${ticket}$`));
			await tab.close();
		}
		await expect(page).toHaveURL(/clat-office\/helpdesk/); // the list stays open

		await row.locator("input[type=checkbox]").click();
		await expect(page.getByText("1 selected", { exact: true })).toBeVisible();
		await row.locator('a[href*="/candidates/"]').click();
		await expect(page).toHaveURL(/clat-office\/candidates\//);
		expect(context.pages()).toHaveLength(1); // neither opened the ticket
	});

	test("buttons in the brand colour, field titles in bold", async ({ page }) => {
		await page.goto("/clat-office/records/offline-payments");
		const button = page.getByRole("button", { name: "Custom filter" });
		await expect(button).toBeVisible();
		await page.mouse.move(0, 0);
		const accent = await page.evaluate(() => getComputedStyle(document.body).getPropertyValue("--clat-accent").replace(/[^\d ]/g, "").trim().split(/\s+/).join(", "));
		for (const b of [button, page.getByRole("button", { name: "Export CSV" }), page.getByRole("button", { name: "Next" })])
			await expect(b).toHaveCSS("color", `rgb(${accent})`);
		await expect(page.locator('[data-slot="label"]', { hasText: "Round" })).toHaveCSS("font-weight", "700");
	});

	test("every Approve button is green and every Reject button red, on each page", async ({ page }) => {
		// green / red by the button's own colour: its text, or its fill when it is solid
		const tone = (b) => b.evaluate((el) => {
			const rgb = (c) => c.match(/[\d.]+/g).map((v) => v * (c.startsWith("color(") ? 255 : 1)); // color(srgb 0-1) or rgb(0-255)
			const css = getComputedStyle(el);
			const [r, g, bl] = rgb(css.color).slice(0, 3).every((v) => v > 240) ? rgb(css.backgroundColor) : rgb(css.color);
			return g > r && g > bl ? "green" : r > g && r > bl ? "red" : "other";
		});
		const check = async (names, want) => {
			for (const name of names) {
				const b = page.locator("main").getByRole("button", { name, exact: true }).or(page.locator("main").getByRole("link", { name, exact: true })).first();
				await expect(b).toBeVisible();
				await expect.poll(() => tone(b), { message: `${name} is ${want}` }).toBe(want);
			}
		};
		await page.goto("/clat-office/records/offline-payments");
		await page.locator("tbody input[type=checkbox]").first().click();
		await check(["Approve in bulk", "Approve from Excel", "Approve or reject"], "green");

		// one waiting transfer and one waiting request, so the buttons are there on any site
		const reply = (data) => (r) => r.fulfill({ json: { data } });
		await page.route(/offline_bulk\.list_awaiting/, reply({ rows: [{ name: "CLAT-OFP-T", candidate: "C", candidate_name: "Test", utr: "UTR1", amount: 1, payment_date: "2026-12-31", submitted_on: "2026-12-31 10:00:00" }] }));
		await page.route(/field_changes\.list_requests/, reply({ pending: 1, rows: [{ name: "R1", candidate: "C", candidate_name: "Test", label: "Gender", reason: "Wrong", status: "Pending", requested_on: "2026-12-31 10:00:00" }] }));
		await page.goto("/clat-office/offline-approval");
		await page.locator("tbody input[type=checkbox]").first().click();
		await check(["Approve from Excel", "Approve 1"], "green");
		await check(["Reject 1"], "red");
		await page.goto("/clat-office/change-requests");
		await check(["Approve"], "green");
		await check(["Reject"], "red");
		await page.getByRole("button", { name: "Approve", exact: true }).click();
		await expect.poll(() => tone(page.getByRole("dialog").getByRole("button", { name: "Approve", exact: true }))).toBe("green");
	});

	test("phones: cards instead of a wide table, filters behind a button, no sideways scroll", async ({ page }) => {
		await page.setViewportSize({ width: 390, height: 844 });
		await page.goto("/clat-office/records/offline-payments");
		await expect(page.locator("main li").first()).toBeVisible();
		await expect(page.locator("main table")).toHaveCount(0);
		await expect(page.getByRole("button", { name: "Custom filter" })).toBeHidden();
		await page.getByRole("button", { name: "Filters" }).click();
		await expect(page.getByRole("button", { name: "Custom filter" })).toBeVisible();
		expect(await page.evaluate(() => { const m = document.querySelector("main"); return m.scrollWidth - m.clientWidth; })).toBe(0);
	});
});
