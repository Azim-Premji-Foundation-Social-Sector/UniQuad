// Portal notifications end-to-end: the bell, the notification centre, settings (push on/off,
// devices, no category choices), deep links, live updates and the Student Portal page.
//
// Run (bench running, developer-mode site on NT_BASE_URL, default http://127.0.0.1:8001):
//   bench --site <site> execute slcm.tests.portal_notifications.setup_e2e.run
//   cd apps/slcm/slcm/tests/portal_notifications/ui && npx playwright test
// NT_SITE (default slcm.local) and NT_BENCH (default ../../../../../..) let the live-update test
// add a notification while the page is open.
//
// Headless Chromium has no push service, so "Turn on" is checked up to the browser's answer:
// the page must explain the outcome, never break.
let pw;
try {
	pw = require("@playwright/test");
} catch {
	pw = require("playwright/test");
}
const { test, expect } = pw;
const { execFileSync } = require("child_process");
const path = require("path");

const USERS = {
	parent: "e2e-nt-parent@example.com",
	student: "e2e-nt-student@example.com",
	faculty: "e2e-nt-faculty@example.com",
};
const SITE = process.env.NT_SITE || "slcm.local";
const BENCH = process.env.NT_BENCH || path.resolve(__dirname, "../../../../../..");

// Signed-in sessions made by setup_e2e (faculty and students may only sign in with Google)
let SIDS = {};

async function signIn(page, who, baseURL) {
	expect(SIDS[who], "setup_e2e gave no session").toBeTruthy();
	await page.context().addCookies([{ name: "sid", value: SIDS[who], url: baseURL }]);
}

/** Collect console errors, uncaught exceptions and 5xx responses. */
function watch(page) {
	const problems = [];
	page.on("console", (m) => {
		const text = m.text();
		// Browser messages, not app errors: a refused dev socket.io port (polling covers it), and
		// Chrome's note that test (incognito) profiles have no Push API
		if (m.type() === "error" && !/socket\.io|WebSocket|Push API in incognito/i.test(text)) problems.push(`console: ${text}`);
	});
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

async function api(page, method, params = {}, post = false) {
	const url = `/api/method/slcm.api.portal_notifications.${method}`;
	const res = post
		? await page.request.post(url, {
				form: params,
				headers: { "X-Frappe-CSRF-Token": await page.evaluate(() => window.csrf_token || "") },
			})
		: await page.request.get(url, { params });
	expect(res.ok(), `${method}: ${res.status()}`).toBeTruthy();
	return (await res.json()).message;
}

function bell(page) {
	return page.getByRole("button", { name: /^Notifications/ }).first();
}

// Fresh users, notifications and sessions for every test, so tests don't depend on each other
function seed() {
	const out = execFileSync("bench", ["--site", SITE, "execute", "slcm.tests.portal_notifications.setup_e2e.run"], { cwd: BENCH, encoding: "utf8" });
	const line = out.trim().split("\n").reverse().find((l) => l.startsWith("{"));
	SIDS = JSON.parse(line).sids;
}

test.describe("Public files", () => {
	test("each portal serves its own service worker and the student manifest", async ({ request }) => {
		for (const [file, path_] of [["parent-portal-sw.js", "/parent-portal"], ["faculty-portal-sw.js", "/faculty-portal"], ["student-portal-sw.js", "/student-portal"]]) {
			const res = await request.get(`/${file}`);
			expect(res.status()).toBe(200);
			const body = await res.text();
			expect(body).toContain(`const PORTAL_PATH = '${path_}'`);
			expect(body).toContain("addEventListener('push'");
			expect(body).not.toContain("__SLCM_");
		}
		const m = await (await request.get("/student-portal.webmanifest")).json();
		expect([m.scope, m.start_url, m.display]).toEqual(["/student", "/student-portal", "standalone"]);
	});

	test("the notification API refuses guests", async ({ request }) => {
		const res = await request.get("/api/method/slcm.api.portal_notifications.get_feed", { params: { portal: "parent" } });
		expect([401, 403]).toContain(res.status());
	});
});

test.describe("Parent Portal", () => {
	test.beforeEach(async ({ page, baseURL }) => {
		seed();
		await signIn(page, "parent", baseURL);
	});

	test("bell shows the unread count and the latest notifications", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/parent-portal");
		await expect(bell(page)).toHaveAccessibleName(/3 unread/);
		await bell(page).click();
		const panel = page.getByRole("dialog", { name: /^Notifications/ });
		await expect(panel.getByText("E2E ward was marked absent")).toBeVisible();
		await expect(panel.getByText("Payment received: ₹ 62,500.00")).toBeVisible();
		await expect(panel.getByRole("link", { name: "View all notifications" })).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("opening a notification goes to its page and marks it read", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/parent-portal");
		await bell(page).click();
		await page.getByRole("dialog", { name: /^Notifications/ }).getByText("Payment received: ₹ 62,500.00").click();
		await expect(page).toHaveURL(/\/parent-portal\/fees\?ward=STUD-/);
		await expect(page).not.toHaveURL(/[?&]n=/);
		await expect(bell(page)).toHaveAccessibleName(/2 unread/);
		expect(problems).toEqual([]);
	});

	test("a link with ?n= (from a push) marks it read and tidies the address", async ({ page }) => {
		await page.goto("/parent-portal");
		const feed = await api(page, "get_feed", { portal: "parent", status: "unread" });
		const item = feed.items.find((i) => i.title.includes("absent"));
		await page.goto(item.url);
		await expect(page).toHaveURL(/\/parent-portal\/attendance\?ward=STUD-/);
		await expect(page).not.toHaveURL(/[?&]n=/);
		await expect.poll(async () => (await api(page, "get_feed", { portal: "parent", status: "unread" })).items.map((i) => i.name)).not.toContain(item.name);
	});

	test("notification centre: filters, search, read state, dismiss with undo", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/parent-portal/notifications");
		await expect(page.getByRole("heading", { name: "Notifications", level: 1 })).toBeVisible();
		const rows = page.locator("main li").filter({ has: page.getByRole("button", { name: "Dismiss" }) });
		await expect(rows).toHaveCount(3);

		await page.getByPlaceholder("Search notifications").fill("meeting");
		await expect(rows).toHaveCount(1);
		await page.getByPlaceholder("Search notifications").fill("");
		await page.getByLabel("Category").selectOption("Payment Confirmation");
		await expect(rows).toHaveCount(1);
		await page.getByLabel("Category").selectOption("");
		await expect(rows).toHaveCount(3);

		await page.getByRole("tab", { name: /Unread/ }).click();
		const unreadBefore = await api(page, "get_unread_count", { portal: "parent" });
		await expect(rows).toHaveCount(unreadBefore);
		await rows.first().getByRole("button", { name: "Mark as read" }).click();
		await expect.poll(() => api(page, "get_unread_count", { portal: "parent" })).toBe(unreadBefore - 1);

		await page.getByRole("tab", { name: "All" }).click();
		await expect(rows).toHaveCount(3);
		await rows.first().getByRole("button", { name: "Dismiss" }).click();
		await expect(rows).toHaveCount(2);
		await page.getByRole("button", { name: "Undo" }).click();
		await expect(rows).toHaveCount(3);

		await page.getByRole("button", { name: "Mark all as read" }).click();
		await page.getByRole("tab", { name: /Unread/ }).click();
		await expect(page.getByText("You're all caught up")).toBeVisible();
		await expect(bell(page)).not.toHaveAccessibleName(/unread/);
		expect(problems).toEqual([]);
	});

	test("settings: push on this device and devices only, no category choices", async ({ page, context }) => {
		const problems = watch(page);
		await context.grantPermissions(["notifications"]);
		await page.goto("/parent-portal/notifications/settings");
		await expect(page.getByRole("heading", { name: "Push notifications on this device" })).toBeVisible();
		await expect(page.getByRole("heading", { name: "Your devices" })).toBeVisible();
		await expect(page.getByText(/What you get notified about/i)).toHaveCount(0);
		await expect(page.getByRole("switch")).toHaveCount(0);
		await expect(page.getByText("The institution decides which updates are sent.")).toBeVisible();

		await page.getByRole("button", { name: "Turn on" }).click();
		// Headless Chromium has no push service: either it subscribes, or the page says why not
		await expect(page.getByRole("status").or(page.getByText("On", { exact: true }))).toBeVisible({ timeout: 20000 });
		expect(problems).toEqual([]);
	});

	test("a notification sent while the page is open shows up without a reload", async ({ page }) => {
		await page.goto("/parent-portal");
		const before = await api(page, "get_unread_count", { portal: "parent" });
		execFileSync("bench", ["--site", SITE, "execute", "slcm.tests.portal_notifications.setup_e2e.seed_one",
			"--kwargs", JSON.stringify({ portal: "parent", title: "Live notification" })], { cwd: BENCH, stdio: "pipe" });
		// Realtime, or the visibility/poll fallback
		await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
		await expect(bell(page)).toHaveAccessibleName(new RegExp(`${before + 1} unread`), { timeout: 20000 });
	});

	test("phone: the bell panel and the centre fit the screen", async ({ page }) => {
		await page.setViewportSize({ width: 375, height: 760 });
		await page.goto("/parent-portal/notifications");
		await expect(page.getByRole("heading", { name: "Notifications", level: 1 })).toBeVisible();
		expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
		await bell(page).click();
		const box = await page.getByRole("dialog", { name: /^Notifications/ }).boundingBox();
		expect(box.x).toBeGreaterThanOrEqual(0);
		expect(box.x + box.width).toBeLessThanOrEqual(375);
	});

	test("another portal's notifications are refused", async ({ page }) => {
		await page.goto("/parent-portal");
		const res = await page.request.get("/api/method/slcm.api.portal_notifications.get_feed", { params: { portal: "faculty" } });
		expect(res.status()).toBe(403);
	});
});

test.describe("Faculty Portal", () => {
	test.beforeEach(async ({ page, baseURL }) => {
		seed();
		await signIn(page, "faculty", baseURL);
	});

	test("bell, centre and settings", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/faculty-portal");
		await expect(bell(page)).toHaveAccessibleName(/2 unread/);
		await bell(page).click();
		await page.getByRole("dialog", { name: /^Notifications/ }).getByText("Condonation request from E2E Student").click();
		await expect(page).toHaveURL(/\/faculty-portal\/attendance\?tab=condonation/);
		await page.goto("/faculty-portal/notifications");
		await expect(page.getByText("Grade submission closes Friday")).toBeVisible();
		await page.getByRole("link", { name: "Settings" }).click();
		await expect(page).toHaveURL(/\/faculty-portal\/notifications\/settings/);
		await expect(page.getByRole("heading", { name: "Push notifications on this device" })).toBeVisible();
		expect(problems).toEqual([]);
	});
});

test.describe("Student Portal", () => {
	test.beforeEach(async ({ page, baseURL }) => {
		seed();
		await signIn(page, "student", baseURL);
	});

	test("stored notifications in the bell and on the page, with push settings", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/student-portal/notifications");
		await expect(page.locator(".nt-item", { hasText: "Room changed for Jurisprudence" })).toBeVisible();
		await expect(page.getByRole("heading", { name: "Push notifications on this device" })).toBeVisible();
		await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "/student-portal.webmanifest");
		// Opening it marks it read on the server (?n=) and the address is tidied
		await page.locator(".nt-item", { hasText: "Room changed for Jurisprudence" }).click();
		await expect(page).toHaveURL(/\/student-portal\/timetable$/);
		await expect.poll(async () => (await api(page, "get_feed", { portal: "student", status: "unread" })).items.map((i) => i.title)).not.toContain("Room changed for Jurisprudence");
		expect(problems).toEqual([]);
	});
});

// A real push through Google's push service (FCM): installed Google Chrome with a persistent
// profile (Playwright's own Chromium has no push service). Opt in with NT_CHROME=<path to chrome>,
// e.g. NT_CHROME=/opt/google/chrome/chrome; needs internet access from the bench.
test.describe("Real push (installed Chrome)", () => {
	test.skip(!process.env.NT_CHROME, "set NT_CHROME to an installed Google Chrome to run");

	test("turn on, then a notification arrives through the service worker", async ({ baseURL }) => {
		test.setTimeout(120_000);
		seed();
		const os = require("os");
		const fs = require("fs");
		const profile = fs.mkdtempSync(path.join(os.tmpdir(), "slcm-push-"));
		const ctx = await pw.chromium.launchPersistentContext(profile, {
			executablePath: process.env.NT_CHROME,
			headless: true,
			args: ["--headless=new"],
		});
		try {
			await ctx.grantPermissions(["notifications"], { origin: baseURL });
			await ctx.addCookies([{ name: "sid", value: SIDS.parent, url: baseURL }]);
			const page = ctx.pages()[0] || (await ctx.newPage());
			const problems = watch(page);
			await page.goto(`${baseURL}/parent-portal/notifications/settings`);
			await page.getByRole("button", { name: "Turn on" }).click();
			await expect(page.getByText("On", { exact: true })).toBeVisible({ timeout: 60000 });
			await expect(page.getByText("This device", { exact: true })).toBeVisible();

			await page.evaluate(() => {
				window.__pushes = [];
				navigator.serviceWorker.addEventListener("message", (e) => window.__pushes.push(e.data));
			});
			execFileSync("bench", ["--site", SITE, "execute", "slcm.tests.portal_notifications.setup_e2e.seed_one",
				"--kwargs", JSON.stringify({ portal: "parent", title: "Real push via FCM" })], { cwd: BENCH, stdio: "pipe" });
			await expect.poll(() => page.evaluate(() => window.__pushes.length), { timeout: 30000 }).toBeGreaterThan(0);
			const shown = await page.evaluate(async () => {
				const reg = await navigator.serviceWorker.getRegistration("/parent");
				return (await reg.getNotifications()).map((n) => ({ title: n.title, url: n.data && n.data.url }));
			});
			expect(shown.some((n) => n.title === "Real push via FCM" && /^\/parent-portal\?n=/.test(n.url))).toBeTruthy();
			expect(problems).toEqual([]);
		} finally {
			await ctx.close();
			fs.rmSync(profile, { recursive: true, force: true });
		}
	});
});

// Push is on by default (shared/notifications/push.js + PushPrompt.vue). Real subscriptions need
// Google's push service, so like the test above this runs in installed Chrome (NT_CHROME).
// Getting a subscription from FCM can take ~30 s in headless Chrome.
test.describe("Push on by default (installed Chrome)", () => {
	test.skip(!process.env.NT_CHROME, "set NT_CHROME to an installed Google Chrome to run");
	const PORTALS = { parent: "/parent-portal", faculty: "/faculty-portal", student: "/student-portal" };

	async function chrome(baseURL, who, grant) {
		const os = require("os");
		const fs = require("fs");
		const profile = fs.mkdtempSync(path.join(os.tmpdir(), "slcm-push-default-"));
		const ctx = await pw.chromium.launchPersistentContext(profile, {
			executablePath: process.env.NT_CHROME,
			headless: true,
			args: ["--headless=new"],
		});
		if (grant) await ctx.grantPermissions(["notifications"], { origin: baseURL });
		await ctx.addCookies([{ name: "sid", value: SIDS[who], url: baseURL }]);
		const page = ctx.pages()[0] || (await ctx.newPage());
		const close = async () => {
			await ctx.close();
			fs.rmSync(profile, { recursive: true, force: true });
		};
		return { ctx, page, close };
	}
	const subscribed = (page, who) =>
		page.evaluate(async (scope) => {
			const reg = await navigator.serviceWorker.getRegistration(scope);
			return !!(reg && (await reg.pushManager.getSubscription()));
		}, `/${who}`);
	const devices = async (page, who) => (await api(page, "get_devices", { portal: who })).length;

	for (const [who, home] of Object.entries(PORTALS)) {
		test(`${who}: browser not asked yet → "Turn on notifications" card after the install card`, async ({ baseURL }) => {
			test.setTimeout(150_000);
			seed();
			const { ctx, page, close } = await chrome(baseURL, who, false);
			try {
				const problems = watch(page);
				const card = page.getByRole("dialog", { name: "Turn on notifications" });
				await page.goto(`${baseURL}${home}`);
				// The install card comes first; the push card waits for it (same corner)
				const install = page.getByRole("dialog", { name: /^Install .* Portal$/ });
				await expect(install).toBeVisible({ timeout: 10000 });
				await page.waitForTimeout(3000);
				await expect(card).toBeHidden();
				await install.getByRole("button", { name: "Not now" }).click();
				await expect(card).toBeVisible();
				// Stands in for the person pressing "Allow" in the browser's own dialog
				await ctx.grantPermissions(["notifications"], { origin: baseURL });
				await card.getByRole("button", { name: "Turn on" }).click();
				await expect(card).toBeHidden({ timeout: 90000 });
				expect(await subscribed(page, who)).toBeTruthy();
				expect(await devices(page, who)).toBe(1);
				await page.reload();
				await page.waitForTimeout(4000);
				await expect(card).toBeHidden();
				expect(problems).toEqual([]);
			} finally {
				await close();
			}
		});

		test(`${who}: browser already allows → subscribed without a tap; Turn off sticks`, async ({ baseURL }) => {
			test.setTimeout(180_000);
			seed();
			const { page, close } = await chrome(baseURL, who, true);
			try {
				const problems = watch(page);
				await page.goto(`${baseURL}${home}`);
				await expect.poll(() => subscribed(page, who), { timeout: 90000 }).toBeTruthy();
				await expect.poll(() => devices(page, who), { timeout: 10000 }).toBe(1);
				await expect(page.getByRole("dialog", { name: "Turn on notifications" })).toHaveCount(0);

				await page.goto(`${baseURL}${home}/notifications/settings`);
				await expect(page.getByText("On", { exact: true })).toBeVisible({ timeout: 20000 });
				await page.getByRole("button", { name: "Turn off on this device" }).click();
				await expect(page.getByText("Off", { exact: true })).toBeVisible({ timeout: 20000 });

				// Turned off by the user: not switched back on by itself, no card either
				await page.goto(`${baseURL}${home}`);
				await page.waitForTimeout(6000);
				expect(await subscribed(page, who)).toBeFalsy();
				expect(await devices(page, who)).toBe(0);
				await expect(page.getByRole("dialog", { name: "Turn on notifications" })).toHaveCount(0);
				expect(problems).toEqual([]);
			} finally {
				await close();
			}
		});
	}
});
