// Faculty Portal (Vue) end-to-end tests: the sign-in page and PWA, every page without errors,
// phone width without sideways scrolling, the navbar / sidebar / dark mode, settings-driven panels,
// and the My Courses, Venue Booking, Settings and Helpdesk screens.
//
// Run (bench running, site on FACULTY_PORTAL_BASE_URL, default http://127.0.0.1:8001):
//   cd apps/slcm/slcm/tests/faculty_portal/ui
//   FACULTY_PORTAL_SID=<sid cookie of a signed-in faculty member> npx playwright test
// Faculty sign in with Google, so the signed-in tests take a session id. The user needs the
// slcm_Faculty role and a linked Faculty record. Without it only the signed-out tests run.
// Nothing is written to the site (dialogs are opened and cancelled).
const { test, expect } = require("@playwright/test");

const SID = process.env.FACULTY_PORTAL_SID || "";
const PAGES = [
	"/faculty-portal",
	"/faculty-portal/communication",
	"/faculty-portal/my-classes",
	"/faculty-portal/attendance",
	"/faculty-portal/marks",
	"/faculty-portal/venue-booking",
	"/faculty-portal/profile",
	"/faculty-portal/settings",
];

async function signIn(context, baseURL) {
	await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	// Keep the install popup out of the way of the page checks
	await context.addInitScript(() => sessionStorage.setItem("slcm-faculty-install-dismissed", "1"));
}

/** Console errors, uncaught exceptions and 5xx responses (a private profile photo's 403 is fine). */
function watch(page) {
	const problems = [];
	page.on("console", (m) => m.type() === "error" && !/status of 403/.test(m.text()) && problems.push(`console: ${m.text()}`));
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

// ── Signed out ────────────────────────────────────────────────────────────────

test.describe("Faculty sign-in and installable app", () => {
	test("/faculty is the sign-in page on the Faculty & Student tab, with the app manifest", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/faculty");
		await expect(page).toHaveURL(/\/faculty\?tab=faculty-student/);
		await expect(page.getByRole("radio", { name: /Faculty & Student/ })).toHaveAttribute("aria-checked", "true");
		await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "/faculty-portal.webmanifest");
		expect(problems).toEqual([]);
	});

	test("manifest and service worker are public, with scope /faculty", async ({ request }) => {
		const manifest = await request.get("/faculty-portal.webmanifest");
		expect(manifest.status()).toBe(200);
		const m = await manifest.json();
		expect(m.scope).toBe("/faculty");
		expect(m.start_url).toBe("/faculty");
		expect(m.display).toBe("standalone");
		expect(m.icons.some((i) => i.purpose === "maskable")).toBeTruthy();
		const sw = await request.get("/faculty-portal-sw.js");
		expect(sw.status()).toBe(200);
		expect(sw.headers()["content-type"]).toContain("javascript");
	});

	test("the portal and the old login link send a signed-out visitor to /faculty", async ({ page }) => {
		await page.goto("/faculty-portal/marks");
		await expect(page).toHaveURL(/\/faculty\?(.*&)?redirect-to=%2Ffaculty-portal%2Fmarks/);
		await page.goto("/faculty/login?redirect-to=/faculty-portal/attendance");
		await expect(page).toHaveURL(/\/faculty\?(.*&)?redirect-to=%2Ffaculty-portal%2Fattendance/);
	});

	test("install popup offers the steps on a phone", async ({ browser }) => {
		const ctx = await browser.newContext({
			viewport: { width: 390, height: 844 },
			userAgent: "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36",
		});
		const page = await ctx.newPage();
		await page.goto("/faculty");
		const popup = page.getByRole("dialog", { name: /Install Faculty Portal/ });
		await expect(popup).toBeVisible();
		await popup.getByRole("button", { name: "Install" }).click();
		await expect(popup.getByText("Install app")).toBeVisible();
		await popup.getByRole("button", { name: "Got it" }).click();
		await expect(popup).toBeHidden();
		await ctx.close();
	});
});

// ── Signed in ─────────────────────────────────────────────────────────────────

test.describe("Faculty Portal pages", () => {
	test.skip(!SID, "set FACULTY_PORTAL_SID");
	test.beforeEach(async ({ context, baseURL }) => signIn(context, baseURL));

	for (const path of PAGES) {
		test(`${path} loads without errors`, async ({ page }) => {
			const problems = watch(page);
			await page.goto(path);
			await expect(page.locator("#fp-main h1, #fp-main [aria-label='Faculty details']").first()).toBeVisible();
			await page.waitForLoadState("networkidle");
			await expect(page.getByText(/Unable to load/)).toHaveCount(0);
			expect(problems).toEqual([]);
		});

		test(`${path} fits a 360px phone`, async ({ browser, baseURL }) => {
			const ctx = await browser.newContext({ viewport: { width: 360, height: 780 } });
			await signIn(ctx, baseURL);
			const page = await ctx.newPage();
			await page.goto(path);
			await page.waitForLoadState("networkidle");
			const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
			expect(overflow).toBeLessThanOrEqual(0);
			await expect(page.getByRole("navigation", { name: "Sections" })).toBeVisible();
			await ctx.close();
		});
	}

	test("menu, account menu and phone drawer", async ({ page }) => {
		await page.goto("/faculty-portal");
		const menu = page.getByRole("navigation", { name: "Main menu" });
		for (const label of ["Dashboard", "Announcements", "My Courses", "Attendance", "Grades", "Venue Booking"]) {
			await expect(menu.getByRole("link", { name: label })).toBeVisible();
		}
		await menu.getByRole("link", { name: "My Courses" }).click();
		await expect(page).toHaveURL(/\/faculty-portal\/my-classes/);
		await expect(menu.getByRole("link", { name: "My Courses" })).toHaveAttribute("aria-current", "page");
		await page.getByRole("button", { name: /Account menu/ }).click();
		await page.getByRole("menuitem", { name: "Settings" }).click();
		await expect(page).toHaveURL(/\/faculty-portal\/settings/);
	});

	test("dark mode is remembered on this device", async ({ page }) => {
		await page.goto("/faculty-portal");
		await page.getByRole("button", { name: "Switch to dark mode" }).click();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
		await page.reload();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
		await page.getByRole("button", { name: "Switch to light mode" }).click();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
	});

	test("sidebar collapses to icons and stays collapsed", async ({ page }) => {
		await page.goto("/faculty-portal");
		await page.getByRole("button", { name: "Collapse sidebar" }).click();
		await expect(page.locator("#fp-sidebar")).toHaveClass(/fp-mini/);
		await page.reload();
		await expect(page.locator("#fp-sidebar")).toHaveClass(/fp-mini/);
		await page.getByRole("button", { name: "Expand sidebar" }).click();
		await expect(page.locator("#fp-sidebar")).not.toHaveClass(/fp-mini/);
	});

	test("notifications bell opens", async ({ page }) => {
		await page.goto("/faculty-portal");
		await page.getByRole("button", { name: /^Notifications/ }).click();
		// The shared portal bell (src/shared/notifications)
		const panel = page.getByRole("dialog", { name: /^Notifications/ });
		await expect(panel.getByText("Latest", { exact: true })).toBeVisible();
		await expect(panel.getByRole("link", { name: "View all notifications" })).toBeVisible();
	});

	test("Attendance tab follows a link while the page is open", async ({ page }) => {
		// Regression: the tab was read from the address once, so the sidebar / bell links did nothing here
		const selected = () => page.locator("[aria-selected='true']").first();
		await page.goto("/faculty-portal/attendance?tab=condonation");
		await expect(selected()).toContainText("Condonation");
		await page.locator("nav").getByRole("link", { name: /Attendance/ }).first().click();
		await expect(page).toHaveURL(/\/attendance$/);
		await expect(selected()).toContainText("Attendance");
	});

	test("My Courses filters and details", async ({ page }) => {
		await page.goto("/faculty-portal/my-classes");
		const search = page.getByRole("textbox", { name: "Search courses" });
		if (!(await search.isVisible())) test.skip(true, "no classes for this faculty member");
		await search.fill("zzzz-no-such-course");
		await expect(page.getByText("No courses found")).toBeVisible();
		await page.getByRole("button", { name: "Clear filters" }).click();
		await page.getByRole("button", { name: "Details" }).first().click();
		const dialog = page.getByRole("dialog");
		await expect(dialog.getByText(/Enrolled students/)).toBeVisible();
		await expect(dialog.getByRole("link", { name: "Take attendance" })).toHaveAttribute("href", /\/faculty-portal\/attendance\?class_name=/);
	});

	test("Venue Booking: new booking checks the form before sending", async ({ page }) => {
		await page.goto("/faculty-portal/venue-booking");
		await page.getByRole("button", { name: "New booking" }).first().click();
		const dialog = page.getByRole("dialog", { name: "New venue booking" });
		await dialog.getByRole("button", { name: "Submit booking" }).click();
		await expect(dialog.getByText("Please select a venue type.")).toBeVisible();
		await expect(dialog.getByText("Event / purpose is required.")).toBeVisible();
		await dialog.getByRole("button", { name: "Cancel" }).click();
		await expect(dialog).toBeHidden();
	});

	test("Settings: password form checks before sending", async ({ page }) => {
		await page.goto("/faculty-portal/settings");
		await page.getByRole("button", { name: "Update password" }).click();
		await expect(page.getByText("Enter your current password.")).toBeVisible();
	});
});
