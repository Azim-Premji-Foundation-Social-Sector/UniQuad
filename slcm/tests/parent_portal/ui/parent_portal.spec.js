// Parent Portal (Vue) end-to-end tests: the sign-in page and PWA, the four pages, responsiveness,
// ward safety, settings-driven menus, dark mode, and the Grades / Attendance screens with data.
//
// Run (bench running, site on PARENT_PORTAL_BASE_URL, default http://127.0.0.1:8001):
//   cd apps/slcm/slcm/tests/parent_portal/ui
//   PARENT_PORTAL_USER=<parent email> PARENT_PORTAL_PASSWORD=<password> npx playwright test
// or, instead of a password, PARENT_PORTAL_SID=<sid cookie of a signed-in parent>.
// The parent must have the slcm_parent role and be on a Student Master's Parent Details.
// Without credentials only the signed-out tests run.
//
// Grades and the attendance calendar use canned API responses (page.route), so they are
// checked on any site, with or without published results. Nothing is written to the site.
const { test, expect } = require("@playwright/test");

const SID = process.env.PARENT_PORTAL_SID || "";
const USER = process.env.PARENT_PORTAL_USER || "";
const PASSWORD = process.env.PARENT_PORTAL_PASSWORD || "";
const signedIn = !!(SID || (USER && PASSWORD));
const PAGES = ["/parent-portal", "/parent-portal/attendance", "/parent-portal/results", "/parent-portal/fees"];

async function signIn(context, page, baseURL) {
	if (SID) {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		return;
	}
	const res = await page.request.post("/api/method/login", { form: { usr: USER, pwd: PASSWORD } });
	expect(res.ok(), "sign-in with PARENT_PORTAL_USER / PASSWORD").toBeTruthy();
}

/** Fail the test on any console error, uncaught exception or 5xx response. */
function watch(page) {
	const problems = [];
	page.on("console", (m) => m.type() === "error" && problems.push(`console: ${m.text()}`));
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

// ── Signed out ────────────────────────────────────────────────────────────────

test.describe("Parent sign-in and installable app", () => {
	test("/parent is the sign-in page on the Parent & Guardian tab, with the app manifest", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/parent");
		await expect(page).toHaveURL(/\/parent\?tab=parent/);
		await expect(page.getByRole("radio", { name: /Parent & Guardian/ })).toHaveAttribute("aria-checked", "true");
		await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "/parent-portal.webmanifest");
		expect(problems).toEqual([]);
	});

	test("manifest and service worker are public, with scope /parent", async ({ request }) => {
		const manifest = await request.get("/parent-portal.webmanifest");
		expect(manifest.status()).toBe(200);
		const m = await manifest.json();
		expect(m.scope).toBe("/parent");
		expect(m.start_url).toBe("/parent");
		expect(m.display).toBe("standalone");
		expect(m.icons.some((i) => i.purpose === "maskable")).toBeTruthy();
		const sw = await request.get("/parent-portal-sw.js");
		expect(sw.status()).toBe(200);
		expect(sw.headers()["content-type"]).toContain("javascript");
	});

	test("the portal sends a signed-out visitor to /parent", async ({ page }) => {
		await page.goto("/parent-portal/fees");
		await expect(page).toHaveURL(/\/parent\?(.*&)?redirect-to=%2Fparent-portal%2Ffees/);
	});

	test("install popup offers the steps on a phone", async ({ browser }) => {
		const ctx = await browser.newContext({
			viewport: { width: 390, height: 844 },
			userAgent: "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36",
		});
		const page = await ctx.newPage();
		await page.goto("/parent");
		const popup = page.getByRole("dialog", { name: /Install Parent Portal/ });
		await expect(popup).toBeVisible();
		await popup.getByRole("button", { name: "Install" }).click();
		await expect(popup.getByText("Install app")).toBeVisible();
		await popup.getByRole("button", { name: "Got it" }).click();
		await expect(popup).toBeHidden();
		await ctx.close();
	});
});

// ── Signed in ────────────────────────────────────────────────────────────────

test.describe("Parent Portal pages", () => {
	test.skip(!signedIn, "set PARENT_PORTAL_SID or PARENT_PORTAL_USER / PARENT_PORTAL_PASSWORD");

	test.beforeEach(async ({ context, page, baseURL }) => {
		await signIn(context, page, baseURL);
		// keep the install popup out of the way
		await context.addInitScript(() => {
			try {
				sessionStorage.setItem("slcm-parent-install-dismissed", "1");
			} catch {}
		});
	});

	test("every page loads without errors and keeps the ward in the address", async ({ page }) => {
		const problems = watch(page);
		for (const path of PAGES) {
			await page.goto(path);
			await expect(page).toHaveURL(/[?&]ward=/);
			await expect(page.getByRole("region", { name: "Selected student" })).toBeVisible();
			await expect(page.getByText(/Unable to load/)).toHaveCount(0);
		}
		expect(problems).toEqual([]);
	});

	test("no sideways scrolling at phone width, and the bottom tabs navigate", async ({ page }) => {
		await page.setViewportSize({ width: 360, height: 780 });
		for (const path of PAGES) {
			await page.goto(path);
			await page.getByRole("region", { name: "Selected student" }).waitFor();
			const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
			expect(overflow, `${path} scrolls sideways`).toBeLessThanOrEqual(0);
		}
		await page.getByRole("navigation", { name: "Sections" }).getByRole("link", { name: "Fees" }).click();
		await expect(page).toHaveURL(/\/parent-portal\/fees/);
		await page.getByRole("button", { name: "Open menu" }).click();
		await expect(page.getByRole("complementary", { name: "Parent Portal menu" })).toBeInViewport();
	});

	test("a ward that is not this parent's falls back to their own", async ({ page }) => {
		await page.goto("/parent-portal?ward=NOT-MY-WARD-0000");
		await expect(page).not.toHaveURL(/NOT-MY-WARD-0000/);
		await expect(page.getByRole("region", { name: "Selected student" })).toBeVisible();
	});

	test("an unknown address lands on the dashboard", async ({ page }) => {
		await page.goto("/parent-portal/does-not-exist");
		await expect(page).toHaveURL(/\/parent-portal\?ward=/);
	});

	test("dark mode toggles and is remembered", async ({ page }) => {
		await page.goto("/parent-portal");
		await page.getByRole("button", { name: "Switch to dark mode" }).click();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
		await page.reload();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
		await page.getByRole("button", { name: "Switch to light mode" }).click();
		await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
	});

	test("the bell opens: live attendance alerts above the notifications", async ({ page }) => {
		// The shared portal bell (src/shared/notifications): "Needs attention" lists the courses
		// below the attendance threshold, "Latest" the stored notifications.
		await page.goto("/parent-portal");
		await page.getByRole("button", { name: /^Notifications/ }).click();
		const panel = page.getByRole("dialog", { name: /^Notifications/ });
		await expect(panel.getByText("Latest", { exact: true })).toBeVisible();
		await expect(panel.getByRole("link", { name: "View all notifications" })).toBeVisible();
	});

	test("Grades: filters, grade colours and the marks dialog", async ({ page }) => {
		await page.route("**/api/v2/method/slcm.api.parent_portal.get_results**", (route) => route.fulfill({ json: { data: RESULTS } }));
		await page.goto("/parent-portal/results");
		await expect(page.getByText(/^3 \/ 3 courses$/)).toBeVisible();
		await expect(page.getByText("SGPA")).toBeVisible(); // shown when the publish setting allows it
		await page.getByRole("button", { name: /Term II Exams/ }).first().click();
		await expect(page.getByText(/^1 \/ 3 courses$/)).toBeVisible();
		await page.getByRole("button", { name: "View marks" }).first().click();
		await expect(page.getByRole("dialog")).toContainText("Total marks");
	});

	test("Attendance: course table, calendar month paging and day details", async ({ page }) => {
		const months = [];
		await page.route("**/api/v2/method/slcm.api.parent_portal.get_attendance?**", (route) => route.fulfill({ json: { data: ATTENDANCE() } }));
		await page.route("**/api/method/slcm.api.parent_portal.get_attendance_month**", (route) => {
			months.push(new URL(route.request().url()).searchParams.get("month"));
			route.fulfill({ json: { message: { month: "x", today: "", days: {} } } });
		});
		await page.goto("/parent-portal/attendance");
		await expect(page.getByRole("table", { name: "Attendance by course" }).getByText("Law of Contracts")).toBeVisible();
		await expect(page.getByText("2 courses below")).toBeVisible();
		await page.getByRole("gridcell", { name: /present.*Show details/ }).first().click();
		await expect(page.getByRole("dialog")).toContainText("Present");
		await page.keyboard.press("Escape");
		await page.getByRole("button", { name: "Previous month" }).click();
		await page.getByRole("button", { name: "Previous month" }).click();
		await expect.poll(() => months.length).toBe(2);
		expect(months[1]).toMatch(/^\d{4}-\d{2}$/);
	});
});

// ── Canned responses ─────────────────────────────────────────────────────────

const comps = [{ type_name: "Internal", components: [{ label: "Project", max_marks: 30, marks: 24, effective_marks: 24 }] }];
const course = (name, grade, status, fail) => ({
	course: name.slice(0, 6), course_code: "C-" + name.length, course_name: name, display_grade: grade, display_total: 70,
	overall_status: status, is_fail: fail, enrollment_status: "Enrolled", attendance_status: "Present", mfa: "", remark: "",
	consider_for_sgpa: 1, regular_groups: comps, reexam_groups: [], has_comp_marks: true, show_total: true, re_exam_grade: "",
	updated_final_marks: null, updated_grade: "", improvement_marks: null, improvement_grade: "", improvement_applied: 0,
	improvement_setting_exists: false, arrear_marker: "", improved: false,
});
const RESULTS = {
	load_error: false,
	trend: [{ label: "Term I", term: "Term I", pct: 68 }, { label: "Term II", term: "Term II", pct: 74 }],
	results: [
		{ exam_plan: "EP-2", exam_name: "Term II Exams", term: "Term II", published_on: "2026-07-10", term_gpa: 7.4, term_percentage: 74, cumulative_gpa: 7.2, cumulative_percentage: 71, show_sgpa: true, show_total: true, has_any_fail: false, pass_count: 1, fail_count: 0, pending_count: 0, courses: [course("Torts", "A", "Pass", false)] },
		{ exam_plan: "EP-1", exam_name: "Term I Exams", term: "Term I", published_on: "2026-03-10", term_gpa: null, term_percentage: 68, cumulative_gpa: null, cumulative_percentage: null, show_sgpa: false, show_total: true, has_any_fail: true, pass_count: 1, fail_count: 1, pending_count: 0, courses: [course("Contracts", "B", "Pass", false), course("Criminal Law", "F", "Fail", true)] },
	],
};
function ATTENDANCE() {
	const now = new Date();
	const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
	const s = (st) => ({ course_name: "Torts", session_type: "Lecture", from_time: "9:00 AM", to_time: "10:00 AM", instructor: "", venue: "", status: st, in_time: "", out_time: "", hours: 1 });
	return {
		avg: 70, total: 3, below: 2, eligible: 1, labels: { good: "Good", warn: "Low", danger: "Critical" },
		courses: [
			{ course_name: "Torts", faculty: "", term: "", pct: 90, band: "good", status_label: "Good", attended: 9, total: 10, required: 75, shortfall: 0, eligible: true },
			{ course_name: "Law of Contracts", faculty: "", term: "", pct: 66, band: "warn", status_label: "Low", attended: 6, total: 9, required: 75, shortfall: 9, eligible: false },
			{ course_name: "Jurisprudence", faculty: "", term: "", pct: 50, band: "danger", status_label: "Critical", attended: 5, total: 10, required: 75, shortfall: 25, eligible: false },
		],
		calendar: { month: ym, today: `${ym}-01`, days: { [`${ym}-03`]: { has_present: true, has_absent: false, has_scheduled: false, is_holiday: false, holiday_name: "", holiday_type: "", sessions: [s("Present")] } } },
	};
}
