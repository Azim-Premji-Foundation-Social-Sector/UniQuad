// CLAT portal on phones (2026-12-22): the steps are a bottom tab bar, as in the Student, Faculty and
// Parent portals: four steps and More. More opens every step in a sheet from the bottom. On the form,
// Back / Save draft / Next stay in one row (Back is just its arrow). Desktop keeps the sidebar list.
//
// Run (bench running, site on CLAT_BASE_URL, default http://127.0.0.1:8001), with a candidate who is
// still filling the form (Allotted / Form Sent) and has set a portal password:
//   cd apps/slcm/slcm/tests/clat/ui
//   CLAT_PORTAL_TOKEN=<token> npx playwright test clat_portal_mobile_tabs.spec.js
//   bench --site <site> execute slcm.tests.clat.session.make_portal_token --kwargs "{'admit_card_number': '<admit>'}"
// Reads only.
const { test, expect, devices } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";
const { defaultBrowserType, ...PHONE } = devices["iPhone 13"];

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

test.describe("Phone: bottom tab bar", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (a candidate filling the form)");
	test.use(PHONE);

	test.beforeEach(async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
	});

	test("four steps and More at the bottom; the open step is marked", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/clat-admission/overview");
		const bar = page.getByRole("navigation", { name: "Admission steps" });
		await expect(bar).toBeVisible();
		await expect(bar.getByRole("link")).toHaveText([/Overview/, /Form/, /Documents/, /Submit/]);
		await expect(bar.getByRole("button", { name: "More" })).toBeVisible();

		const box = await bar.boundingBox();
		const height = page.viewportSize().height;
		expect(Math.round(box.y + box.height)).toBe(height); // pinned to the bottom
		expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize().width);

		await bar.getByRole("link", { name: /Form/ }).click();
		await expect(page).toHaveURL(/\/clat-admission\/form/);
		await expect(bar.locator("[aria-current=page]")).toHaveText(/Form/);
		expect(problems).toEqual([]);
	});

	test("Back / Save draft / Next in one row, clear of the tab bar", async ({ page }) => {
		await page.goto("/clat-admission/form");
		const back = page.getByRole("link", { name: /^Back: / }).filter({ visible: true });
		const save = page.getByRole("button", { name: /Save draft/ });
		const next = page.getByRole("link", { name: /Next:/ });
		await next.scrollIntoViewIfNeeded();
		const [b, s, n] = await Promise.all([back.boundingBox(), save.boundingBox(), next.boundingBox()]);
		expect(Math.round(b.y)).toBe(Math.round(s.y));
		expect(Math.round(s.y)).toBe(Math.round(n.y));

		// at the end of the page the last line sits above the tab bar
		await page.mouse.wheel(0, 99999);
		const barTop = (await page.getByRole("navigation", { name: "Admission steps" }).boundingBox()).y;
		const footBottom = await page.evaluate(() => {
			const text = [...document.querySelectorAll("footer *")].filter((e) => !e.childElementCount && e.innerText?.trim()).pop();
			return text ? text.getBoundingClientRect().bottom : 0;
		});
		expect(footBottom).toBeLessThanOrEqual(barTop);
	});

	test("More opens every step in a sheet; Esc closes it; a step there marks More", async ({ page }) => {
		await page.goto("/clat-admission/form");
		const more = page.getByRole("navigation", { name: "Admission steps" }).getByRole("button", { name: "More" });
		await more.click();
		const sheet = page.getByRole("dialog", { name: "Admission steps" });
		await expect(sheet).toBeVisible();
		await expect(sheet.getByRole("link", { name: /Helpdesk/ })).toBeVisible();
		await expect(sheet.locator("[aria-current=page]")).toBeFocused();

		await page.keyboard.press("Escape");
		await expect(sheet).toBeHidden();
		await expect(more).toBeFocused();

		await more.click();
		await sheet.getByRole("link", { name: /Helpdesk/ }).click();
		await expect(page).toHaveURL(/\/clat-admission\/helpdesk/);
		await expect(sheet).toBeHidden();
		await expect(more).toHaveClass(/text-clat-accent/);
	});
});

test.describe("Desktop: sidebar, no tab bar", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (a candidate filling the form)");
	test.use({ viewport: { width: 1366, height: 800 } });

	test("the tab bar is hidden; Back shows the step's name", async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.goto("/clat-admission/form");
		await expect(page.getByRole("button", { name: /Save draft/ })).toBeVisible();
		await expect(page.locator("nav.clat-tabbar")).toBeHidden();
		await expect(page.getByRole("link", { name: "Back: Overview" }).filter({ visible: true })).toHaveText(/Back: Overview/);
	});
});
