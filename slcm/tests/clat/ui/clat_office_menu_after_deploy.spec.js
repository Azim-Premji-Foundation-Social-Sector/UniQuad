// CLAT office app, menu without a refresh (2026-12-21). A tab opened before a deploy (bench build)
// asks for page files the build deleted; the menu used to stop switching, silently, until a reload.
// shared/staleChunks.js now loads the clicked address in full. Also: every menu item switches.
//
// Run with CLAT_OFFICE_SID of an office user who sees the whole menu (e.g. Administrator). Read-only.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

test.describe("Office: menu switching without a refresh", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test.beforeEach(async ({ context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	});

	test("a page file deleted by a deploy: the menu still opens the page", async ({ page }) => {
		// without the idle-time loading of the other pages, which would have fetched the file already
		await page.addInitScript(() => (window.requestIdleCallback = () => 0));
		await page.goto("/clat-office/candidates");
		await expect(page.getByRole("heading", { name: "Candidates" }).first()).toBeVisible();
		// as after a deploy: the old lazily loaded files are gone until the page is loaded again
		let deployed = true;
		await page.route(/\/assets\/shared-.*\.js/, (r) => (deployed ? r.fulfill({ status: 404, body: "" }) : r.continue()));
		page.on("request", (r) => r.isNavigationRequest() && (deployed = false));
		await page.getByRole("link", { name: "Change Requests", exact: true }).first().click();
		await expect(page).toHaveURL(/\/clat-office\/change-requests$/);
		await expect(page.getByRole("heading", { name: "Change requests" }).first()).toBeVisible();
	});

	test("every menu item switches the page", async ({ page }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		await page.goto("/clat-office/candidates");
		const items = [
			["Change Requests", /change-requests$/, "Change requests"],
			["Offline Payments", /records\/offline-payments$/, "Offline Payments"],
			["Payments", /records\/payments$/, "Payments"],
			["Dashboard", /clat-office\/$/, "Dashboard"],
			["Candidates", /candidates$/, "Candidates"],
			["Master", /rounds$/, "Master"],
			["Payment Approval", /offline-approval$/, "Offline payment approval"],
			["Reports", /reports$/, "Reports"],
			["Programmes", /records\/programmes$/, "Programmes"],
			["Mail Templates", /records\/mail-templates$/, "Mail Templates"],
			["Settings", /settings$/, "Settings"],
			["Candidates", /candidates$/, "Candidates"],
		];
		for (const [link, url, heading] of items) {
			await page.getByRole("link", { name: link, exact: true }).first().click();
			await expect(page).toHaveURL(url);
			await expect(page.getByRole("heading", { name: heading, exact: true }).first()).toBeVisible();
		}
		expect(problems).toEqual([]);
	});
});
