// Student Portal (Vue) end-to-end tests: the sign-in page and PWA, every page without errors,
// phone widths without sideways scrolling, the navbar / sidebar / tab bar / dark mode, deep links
// and old addresses.
//
// Run (bench running, site on STUDENT_PORTAL_BASE_URL, default http://127.0.0.1:8001):
//   cd apps/slcm/slcm/tests/student_portal/ui
//   STUDENT_PORTAL_SID=<sid of a signed-in student> npx playwright test
// Students sign in with Google, so the signed-in tests take a session id:
//   bench --site <site> execute slcm.tests.student_portal.session.make_sid --kwargs "{'user': '<student user>'}"
// Without it only the signed-out tests run. Nothing is written to the site (dialogs are opened and
// cancelled).
const { test, expect } = require("@playwright/test");

const SID = process.env.STUDENT_PORTAL_SID || "";
const P = "/student-portal";
const PAGES = [
	"", "/announcements", "/courses", "/attendance", "/timetable", "/enrollment",
	"/exam-timetable", "/exam-schedule", "/results", "/grade-appeal", "/re-exam",
	"/fees", "/fee-certificate", "/transcript-request",
	"/hostel", "/venue-booking", "/placement", "/documents", "/leave-request", "/profile",
	"/notifications", "/notifications/settings",
].map((p) => P + p);

async function signIn(context, baseURL) {
	await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	// Keep the install popup out of the way of the page checks
	await context.addInitScript(() => sessionStorage.setItem("slcm-student-install-dismissed", "1"));
}

/** Console errors, uncaught exceptions and 5xx responses (a private photo's 403 is fine). */
function watch(page) {
	const problems = [];
	page.on("console", (m) => m.type() === "error" && !/status of 403/.test(m.text()) && problems.push(`console: ${m.text()}`));
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

async function settled(page) {
	await page.waitForLoadState("networkidle");
	// No page may still show its loading skeleton or the scaffold placeholder
	await expect(page.locator("text=PLACEHOLDER")).toHaveCount(0);
}

// ── Signed out ────────────────────────────────────────────────────────────────

test.describe("Student sign-in and installable app", () => {
	test("/student/login is the sign-in page on the Faculty & Student tab, with the app manifest", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/student/login");
		await expect(page.getByRole("radio", { name: /Faculty & Student/ })).toHaveAttribute("aria-checked", "true");
		await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "/student-portal.webmanifest");
		expect(problems).toEqual([]);
	});

	test("/student and portal pages send a guest to /student/login, keeping the address", async ({ page }) => {
		await page.goto("/student");
		await expect(page).toHaveURL(/\/student\/login(\?tab=faculty-student)?$/);
		await page.goto(`${P}/fees?payment_ref=TX1`);
		await expect(page).toHaveURL(/\/student\/login\?.*redirect-to=%2Fstudent-portal%2Ffees%3Fpayment_ref%3DTX1/);
	});

	test("manifest and service worker are public, with scope /student", async ({ request }) => {
		const manifest = await request.get("/student-portal.webmanifest");
		expect(manifest.status()).toBe(200);
		const m = await manifest.json();
		expect(m.scope).toBe("/student");
		expect(m.start_url).toBe("/student-portal");
		expect(m.display).toBe("standalone");
		const sw = await request.get("/student-portal-sw.js");
		expect(sw.status()).toBe(200);
		expect(await sw.text()).toContain("addEventListener('push'");
	});
});

// ── Signed in ─────────────────────────────────────────────────────────────────

test.describe("Signed-in student", () => {
	test.skip(!SID, "set STUDENT_PORTAL_SID to run");
	test.beforeEach(async ({ context, baseURL }) => signIn(context, baseURL));

	for (const path of PAGES) {
		test(`${path || "/"} loads without errors`, async ({ page }) => {
			const problems = watch(page);
			await page.goto(path);
			await settled(page);
			await expect(page.locator("#student-portal header").first()).toBeVisible();
			await expect(page.getByText(/Unable to load/)).toHaveCount(0);
			expect(problems).toEqual([]);
		});
	}

	for (const width of [320, 390]) {
		test(`no sideways scrolling at ${width}px on any page`, async ({ page }) => {
			test.setTimeout(180_000);
			await page.setViewportSize({ width, height: 800 });
			const wide = [];
			for (const path of PAGES) {
				await page.goto(path);
				await settled(page);
				const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
				if (over > 1) wide.push(`${path} +${over}px`);
			}
			expect(wide).toEqual([]);
		});
	}

	test("sidebar groups, the active page and navigation", async ({ page }) => {
		await page.setViewportSize({ width: 1366, height: 900 });
		await page.goto(P);
		await settled(page);
		await page.evaluate(() => localStorage.removeItem("sp-navgroup"));
		await page.reload();
		await settled(page);
		const menu = page.getByRole("navigation", { name: "Main menu" });
		const academics = menu.getByRole("button", { name: /Academics/ });
		await expect(academics).toHaveAttribute("aria-expanded", "false");
		await academics.click();
		await expect(academics).toHaveAttribute("aria-expanded", "true");
		await menu.getByRole("link", { name: "Courses" }).click();
		await expect(page).toHaveURL(`${P}/courses`);
		await expect(menu.getByRole("link", { name: "Courses" })).toHaveAttribute("aria-current", "page");
		// Hidden pages stay out of the menu
		await expect(menu.getByRole("link", { name: "Leave Requests" })).toHaveCount(0);
	});

	test("sidebar groups collapse as on the old portal: one open, current group opens, remembered", async ({ page }) => {
		await page.setViewportSize({ width: 1366, height: 900 });
		await page.goto(`${P}/announcements`);
		await settled(page);
		await page.evaluate(() => localStorage.removeItem("sp-navgroup"));
		await page.reload();
		await settled(page);
		const menu = page.getByRole("navigation", { name: "Main menu" });
		const group = (name) => menu.getByRole("button", { name: new RegExp(name) });
		// All closed on a page outside the groups; links in a closed group can't be reached
		for (const name of ["Academics", "Examinations", "Services"]) await expect(group(name)).toHaveAttribute("aria-expanded", "false");
		const courses = menu.getByRole("link", { name: "Courses" });
		expect(await courses.evaluate((a) => !!a.closest("[inert]"))).toBe(true);
		// One open at a time
		await group("Academics").click();
		await group("Examinations").click();
		await expect(group("Examinations")).toHaveAttribute("aria-expanded", "true");
		await expect(group("Academics")).toHaveAttribute("aria-expanded", "false");
		expect(await courses.evaluate((a) => !!a.closest("[inert]"))).toBe(true);
		expect(await menu.getByRole("link", { name: "Grades" }).evaluate((a) => !!a.closest("[inert]"))).toBe(false);
		// Remembered after a reload
		await page.reload();
		await settled(page);
		await expect(group("Examinations")).toHaveAttribute("aria-expanded", "true");
		// Opening a page directly opens its group
		await page.goto(`${P}/attendance`);
		await settled(page);
		await expect(group("Academics")).toHaveAttribute("aria-expanded", "true");
		await expect(group("Examinations")).toHaveAttribute("aria-expanded", "false");
		// Closing the current page's group keeps a cue on its header
		await group("Academics").click();
		await expect(menu.locator(".sp-nav-group-header.has-current")).toHaveCount(1);
	});

	test("icons-only sidebar keeps every page reachable; the phone drawer stays full width", async ({ page }) => {
		await page.setViewportSize({ width: 1366, height: 900 });
		await page.goto(P);
		await settled(page);
		await page.getByRole("button", { name: "Collapse sidebar" }).click();
		const menu = page.getByRole("navigation", { name: "Main menu" });
		// No group headers: every menu link is shown as an icon
		await expect(menu.locator(".sp-nav-group-header")).toHaveCount(0);
		const links = menu.getByRole("link");
		const count = await links.count();
		for (let i = 0; i < count; i++) await expect(links.nth(i)).toBeVisible();
		// The desktop preference must not shrink the phone drawer (it used to open 68px wide)
		await page.setViewportSize({ width: 390, height: 844 });
		await page.getByRole("button", { name: "Open menu" }).click();
		// (measured once the slide-in has finished)
		await expect.poll(async () => (await page.locator("#sp-sidebar").boundingBox()).width).toBeGreaterThan(200);
		await expect(menu.getByRole("button", { name: /Services/ })).toBeVisible();
		// Back to the default for the other tests
		await page.setViewportSize({ width: 1366, height: 900 });
		await page.evaluate(() => localStorage.removeItem("sp-sidebar-mini"));
	});

	test("every page shows its skeleton while loading, then the content", async ({ page }) => {
		await page.goto(`${P}/notifications`);
		await settled(page);
		// Slow the page data down so the loading state can be seen
		let slow = true;
		await page.route("**/api/**", async (route) => {
			if (slow) await new Promise((r) => setTimeout(r, 1500));
			await route.continue();
		});
		const router = (path) => page.evaluate((u) => document.querySelector("[data-v-app]").__vue_app__.config.globalProperties.$router.push(u), path);
		const skeleton = page.locator('#sp-main [role="status"][aria-busy="true"]');
		for (const path of PAGES.filter((p) => !p.includes("/notifications"))) {
			await router(path);
			await expect(skeleton, `${path} shows a skeleton while loading`).toBeVisible();
			await expect(skeleton, `${path} replaces the skeleton with its content`).toHaveCount(0, { timeout: 15_000 });
		}
		slow = false;
	});

	test("phone tab bar ends with Helpdesk; the menu button opens the drawer", async ({ page }) => {
		await page.setViewportSize({ width: 390, height: 844 });
		await page.goto(P);
		await settled(page);
		const tabs = page.getByRole("navigation", { name: "Sections" });
		await expect(tabs).toBeVisible();
		await tabs.getByRole("link", { name: /Fees/ }).click();
		await expect(page).toHaveURL(`${P}/fees`);
		// Helpdesk takes the last slot in place of More (the site has the Helpdesk menu on)
		await expect(tabs.getByRole("button", { name: "More" })).toHaveCount(0);
		await tabs.getByRole("link", { name: "Helpdesk" }).click();
		await expect(page).toHaveURL(`${P}/support`);
		await expect(tabs.getByRole("link", { name: "Helpdesk" })).toHaveAttribute("aria-current", "page");
		await page.getByRole("button", { name: "Open menu" }).click();
		await expect(page.getByRole("navigation", { name: "Main menu" })).toBeInViewport();
	});

	test("dark mode switch persists on this device", async ({ page }) => {
		await page.goto(P);
		await settled(page);
		await page.getByRole("button", { name: "Switch to dark mode" }).click();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
		await page.reload();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
		await page.getByRole("button", { name: "Switch to light mode" }).click();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
	});

	test("old addresses land on the right page", async ({ page }) => {
		await page.goto(`${P}/index`);
		await expect(page).toHaveURL(new RegExp(`${P}$`));
		await page.goto(`${P}/no-such-page`);
		await expect(page).toHaveURL(new RegExp(`${P}$`));
	});

	test("dashboard Today's Classes: today only, 3 from the current class, link to the Timetable", async ({ page }) => {
		// Six classes today (served in place of the real list); the clock sits in the 2 PM class
		const at = (h) => ({ name: `E2E-TT-${h}`, course_name: `E2E Course ${h}`, from_time: `${h > 12 ? h - 12 : h}:00 ${h >= 12 ? "PM" : "AM"}`, to_time: `${h > 12 ? h - 12 : h}:50 ${h >= 12 ? "PM" : "AM"}`, venue: "Room 1", faculty: "" });
		const d = new Date();
		await page.clock.setFixedTime(new Date(d.getFullYear(), d.getMonth(), d.getDate(), 14, 10));
		await page.route(/get_dashboard/, async (route) => {
			const res = await route.fetch();
			const body = await res.json();
			const data = body.data || body.message;
			data.panels.show_today_classes = 1;
			data.todays_classes = [9, 10, 11, 14, 15, 16].map(at);
			await route.fulfill({ response: res, json: body });
		});
		await page.goto(P);
		await settled(page);
		const panel = page.locator("section", { has: page.getByRole("heading", { name: "Today's Classes" }) });
		await expect(panel).toContainText("6 classes · 3 left");
		await expect(panel.locator("li")).toHaveCount(3);
		await expect(panel.locator("li").nth(0)).toContainText("E2E Course 14");
		await expect(panel.locator("li").nth(0)).toContainText("Now");
		await expect(panel.locator("li").nth(1)).toContainText("Next");
		await expect(panel).not.toContainText("This week");
		await expect(panel).not.toContainText("Upcoming attendance sessions");
		// Wide screens: the calendar and the left column end level (no empty gap under either)
		await page.setViewportSize({ width: 1440, height: 900 });
		const cal = page.locator("section", { has: page.getByRole("heading", { name: "My Calendar" }) });
		const [l, r] = [await panel.boundingBox(), await cal.boundingBox()];
		expect(Math.abs(l.y + l.height - (r.y + r.height))).toBeLessThan(2);
		await panel.getByText("View all 6 classes in Timetable").click();
		await expect(page).toHaveURL(new RegExp(`${P}/timetable$`));
	});

	test("sign out asks first", async ({ page }) => {
		await page.goto(P);
		await settled(page);
		await page.getByRole("button", { name: /Account menu/ }).click();
		await page.getByRole("menuitem", { name: "Sign out" }).click();
		await expect(page.getByRole("dialog")).toContainText("Sign out?");
		await page.keyboard.press("Escape");
		await expect(page).toHaveURL(new RegExp(`${P}$`));
	});
});
