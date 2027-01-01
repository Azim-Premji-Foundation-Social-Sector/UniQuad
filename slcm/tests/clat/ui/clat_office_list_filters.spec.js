// CLAT office app, list filters (2026-12-21): every list takes its filters from the DocType's
// "In Standard Filter" fields, as Desk does, and has a Custom filter on any field.
//
// Run with CLAT_OFFICE_SID of an office user who can read candidates (e.g. Administrator).
// It changes nothing: it filters lists, and the Helpdesk edit / delete calls are canned.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const CANDIDATE = "CLAT Admission Candidate";

// The server's own count for some filters, with the same session
async function serverCount(page, filters) {
	return page.evaluate(async ([dt, f]) => {
		const r = await fetch(`/api/v2/doctype/${encodeURIComponent(dt)}/count?filters=${encodeURIComponent(JSON.stringify(f))}`);
		return (await r.json()).data;
	}, [CANDIDATE, filters]);
}
// frappe-ui selects are comboboxes: open, then click the option
async function choose(page, combobox, option) {
	await combobox.click();
	await page.getByRole("option", { name: option, exact: true }).click();
}
const subtitle = (page) => page.getByText(/candidates? match these filters/);

test.describe("Office: list filters", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	let problems;
	test.beforeEach(async ({ context, baseURL, page }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		problems = [];
		page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
		page.on("response", (r) => r.status() >= 400 && r.url().includes("/api/") && problems.push(`HTTP ${r.status()} ${r.url()}`));
	});

	test("Candidates: Desk's standard filters, no More filters, kept in the address, Clear", async ({ page }) => {
		await page.goto("/clat-office/candidates");
		const all = await serverCount(page, []);
		const matching = (n) => `${n} candidate${n === 1 ? "" : "s"} match these filters`;
		await expect(subtitle(page)).toHaveText(matching(all));
		// the first standard filters in view; no More filters (other fields: Custom filter)
		const box = (name) => page.getByRole("combobox", { name, exact: true });
		await expect(box("Programme")).toBeVisible();
		await expect(box("Category")).toBeVisible();
		await expect(box("Allotted Category")).toBeVisible();
		await expect(box("University Fee")).toHaveCount(0);
		await expect(page.getByRole("button", { name: /More filters|Fewer filters/ })).toHaveCount(0);

		await choose(page, box("Category"), "OBC");
		await expect(page).toHaveURL(/category=OBC/);
		const obc = await serverCount(page, [["category", "=", "OBC"]]);
		await expect(subtitle(page)).toHaveText(matching(obc));

		// a reload keeps the filter
		await page.reload();
		await expect(box("Category")).toHaveText(/OBC/);
		await expect(subtitle(page)).toHaveText(matching(obc));

		// a standard filter that is not in view but comes in the address is shown with its value
		await page.goto("/clat-office/candidates?university_fee_status=Paid");
		await expect(box("University Fee")).toHaveText(/Paid/);
		const paid = await serverCount(page, [["university_fee_status", "=", "Paid"]]);
		await expect(subtitle(page)).toHaveText(matching(paid));
		for (const cell of await page.locator("tbody tr td:last-child").all()) await expect(cell).toHaveText("Paid");

		await page.getByRole("button", { name: "Clear filters" }).click();
		await expect(subtitle(page)).toHaveText(matching(all));
		await expect(page).not.toHaveURL(/university_fee_status/);
		await expect(box("University Fee")).toHaveCount(0);
		expect(problems).toEqual([]);
	});

	test("Candidates: Custom filter on any field (CLAT Rank > 20)", async ({ page }) => {
		await page.goto("/clat-office/candidates");
		await page.getByRole("button", { name: "Custom filter" }).click();
		const dialog = page.getByRole("dialog", { name: "Custom filters" });
		await dialog.getByRole("combobox", { name: "Filter 1 field" }).click();
		await page.getByRole("option", { name: "CLAT Rank (AIR)" }).click();
		await choose(page, dialog.getByRole("combobox", { name: "Operator" }), ">");
		await dialog.getByPlaceholder("Value").fill("20");
		await dialog.getByRole("button", { name: "Apply" }).click();
		await expect(dialog).toHaveCount(0);

		await expect(page.getByRole("button", { name: "Custom filters (1)" })).toBeVisible();
		await expect(page).toHaveURL(/cf=/);
		const n = await serverCount(page, [["clat_rank", ">", 20]]);
		await expect(subtitle(page)).toHaveText(`${n} candidate${n === 1 ? "" : "s"} match these filters`);
		for (const cell of await page.locator("tbody tr td:nth-child(3)").all()) expect(Number(await cell.innerText())).toBeGreaterThan(20);

		// kept after a reload; Remove all takes it away
		await page.reload();
		await expect(subtitle(page)).toHaveText(`${n} candidate${n === 1 ? "" : "s"} match these filters`);
		await page.getByRole("button", { name: "Custom filters (1)" }).click();
		await dialog.getByRole("button", { name: "Remove all" }).click();
		await dialog.getByRole("button", { name: "Apply" }).click();
		await expect(page.getByRole("button", { name: "Custom filter", exact: true })).toBeVisible();
		await expect(page).not.toHaveURL(/cf=/);
		expect(problems).toEqual([]);
	});

	test("Other lists: standard filters with labels and a Custom filter", async ({ page }) => {
		await page.goto("/clat-office/records/offline-payments");
		await expect(page.getByRole("button", { name: "Custom filter" })).toBeVisible();
		await page.getByRole("button", { name: "Custom filter" }).click();
		const dialog = page.getByRole("dialog", { name: "Custom filters" });
		await expect(dialog.getByRole("combobox", { name: "Filter 1 field" })).toBeVisible();
		await dialog.getByRole("button", { name: "Apply" }).click(); // an incomplete row is dropped
		await expect(page.getByRole("button", { name: "Custom filter", exact: true })).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("Helpdesk: Custom filter on a ticket field (Subject contains)", async ({ page }) => {
		const tickets = (filters) =>
			page.evaluate(async (f) => {
				const q = new URLSearchParams({ tab: "all", ...(f ? { filters: JSON.stringify(f) } : {}) });
				return (await (await fetch(`/api/method/slcm.admission.clat.helpdesk.office_tickets?${q}`)).json()).message;
			}, filters);
		await page.goto("/clat-office/helpdesk?tab=all");
		const any = await tickets();
		test.skip(!any.rows.length, "needs at least one CLAT ticket");
		const word = any.rows[0].subject.trim().split(/\s+/)[0];
		const expected = await tickets([["subject", "like", `%${word}%`]]);

		await page.getByRole("button", { name: "Custom filter" }).click();
		const dialog = page.getByRole("dialog", { name: "Custom filters" });
		await dialog.getByRole("combobox", { name: "Filter 1 field" }).click();
		await page.getByRole("option", { name: "Subject", exact: true }).click();
		await dialog.getByPlaceholder("Value").fill(word);
		await dialog.getByRole("button", { name: "Apply" }).click();
		await expect(page.getByRole("button", { name: "Custom filters (1)" })).toBeVisible();
		await expect(page.getByText(`of ${expected.counts.all}`, { exact: false })).toBeVisible();
		const ids = await page.locator('tbody tr a[href^="/helpdesk/tickets/"]:not([title])').allInnerTexts();
		expect(ids.map((t) => t.trim().replace(/^#/, ""))).toEqual(expected.rows.map((r) => String(r.name)));

		await page.getByRole("button", { name: "Clear filters" }).click();
		await expect(page.getByRole("button", { name: "Custom filter", exact: true })).toBeVisible();
		await expect(page.getByText(`of ${any.counts.all}`, { exact: false })).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("Helpdesk: tick tickets, edit a field, delete (writes are canned)", async ({ page }) => {
		const sent = [];
		for (const m of ["office_update_tickets", "office_delete_tickets"]) {
			await page.route(`**/slcm.admission.clat.helpdesk.${m}`, async (route) => {
				const body = route.request().postDataJSON();
				sent.push([m, body]);
				await route.fulfill({ json: { data: { done: body.names, failed: [] } } });
			});
		}
		await page.goto("/clat-office/helpdesk?tab=all");
		const boxes = page.getByRole("checkbox", { name: /^Select ticket/ });
		await expect(page.locator("tbody tr").first()).toBeVisible();
		await page.waitForLoadState("networkidle");
		test.skip(!(await boxes.count()), "needs at least one CLAT ticket and a CLAT admin");
		const total = await boxes.count();

		await page.getByRole("checkbox", { name: "Select all on this page" }).check();
		await expect(page.getByText(`${total} selected`)).toBeVisible();
		await page.getByRole("button", { name: "Clear selection" }).click();
		await expect(page.getByText(/\d+ selected/)).toHaveCount(0);

		await boxes.first().check();
		if (process.env.CLAT_SHOT) await page.screenshot({ path: `${process.env.CLAT_SHOT}/helpdesk_selected.png` });
		await page.getByRole("button", { name: "Edit field" }).click();
		const dialog = page.getByRole("dialog", { name: "Edit 1 selected" });
		await choose(page, dialog.getByRole("combobox", { name: "Field to change" }), "Priority");
		await choose(page, dialog.getByRole("combobox", { name: "Priority" }), "High");
		if (process.env.CLAT_SHOT) await page.screenshot({ path: `${process.env.CLAT_SHOT}/helpdesk_edit.png` });
		await dialog.getByRole("button", { name: "Update 1" }).click();
		await expect(page.getByText(/\d+ selected/)).toHaveCount(0);

		await boxes.first().check();
		await page.getByRole("button", { name: "Delete", exact: true }).click();
		expect(sent).toHaveLength(1); // nothing is deleted before the confirmation
		await page.getByRole("button", { name: "Delete 1" }).click();
		await expect(page.getByText(/\d+ selected/)).toHaveCount(0);

		expect(sent.map(([m]) => m)).toEqual(["office_update_tickets", "office_delete_tickets"]);
		expect(sent[0][1]).toMatchObject({ fieldname: "priority", value: "High" });
		expect(sent[1][1].names).toHaveLength(1);
		expect(problems).toEqual([]);
	});
});
