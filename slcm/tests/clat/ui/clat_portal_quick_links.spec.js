// CLAT portal, Overview quick links (2026-12-28): cards for the candidate's programme pages on the
// NLSIU website (Admission notifications, Fee notifications) and financial aid (application form,
// Policy, FAQs). Each card is one link that opens in a new tab; the aid form card says "Opens soon"
// until the office sets the form's link.
//
// Run (bench running, site on CLAT_BASE_URL, default http://127.0.0.1:8001) with portal tokens:
//   CLAT_PORTAL_TOKEN=<BA LLB candidate> CLAT_PORTAL_TOKEN_PG=<LL.M. candidate> npx playwright test clat_portal_quick_links.spec.js
//   bench --site <site> execute slcm.tests.clat.session.make_portal_token --kwargs "{'admit_card_number': '<admit>'}"
// Reads only. Expects the default links (patch v2_0.clat_portal_quick_links).
const { test, expect, devices } = require("@playwright/test");

const UG = process.env.CLAT_PORTAL_TOKEN || "";
const PG = process.env.CLAT_PORTAL_TOKEN_PG || "";
const AID = "https://www.nls.ac.in/information/students/financial-aid-for-students/";

async function open(page, token) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(e.message));
	await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), token);
	await page.goto("/clat-admission/overview", { waitUntil: "domcontentloaded" });
	await expect(page.getByRole("heading", { name: "Your programme" })).toBeVisible();
	return problems;
}
const card = (page, name) => page.getByRole("link", { name: new RegExp(`^${name}`) });

for (const [label, token, slug, programme] of [
	["BA LLB", UG, "ba-llb-hons", "B.A., LL.B. (Hons.) Programme"],
	["LL.M.", PG, "llm", "LL.M. Programme"],
]) {
	test.describe(`Overview quick links: ${label}`, () => {
		test.skip(!token, `set the ${label} portal token`);

		test("the programme's own pages, financial aid, new tab", async ({ page }) => {
			const problems = await open(page, token);
			const admission = card(page, "Admission notifications");
			await expect(admission).toHaveAttribute("href", `https://www.nls.ac.in/programme/${slug}/#admission`);
			await expect(admission).toContainText(programme);
			await expect(card(page, "Fee notifications")).toHaveAttribute("href", `https://www.nls.ac.in/programme/${slug}/#fees`);
			await expect(card(page, "Financial Aid Policy")).toHaveAttribute("href", `${AID}financial-aid-policy/`);
			await expect(card(page, "Financial aid FAQs")).toHaveAttribute(
				"href",
				`${AID}frequently-asked-questions-faqs-university-financial-aid/`,
			);
			for (const a of await page.locator("main a[target=_blank]").all()) {
				await expect(a).toHaveAttribute("rel", /noopener/);
			}
			// the application form is not final yet: a card without a link
			await expect(page.getByText("Financial aid application form")).toBeVisible();
			await expect(page.getByText("Opens soon")).toBeVisible();
			await expect(card(page, "Financial aid application form")).toHaveCount(0);
			expect(problems).toEqual([]);
		});
	});
}

test.describe("Overview quick links on a phone", () => {
	test.skip(!PG, "set CLAT_PORTAL_TOKEN_PG");
	const { defaultBrowserType, ...phone } = devices["iPhone 13"];
	test.use(phone);

	test("one card per row, no sideways scrolling", async ({ page }) => {
		await open(page, PG);
		const [a, b] = await Promise.all([
			card(page, "Admission notifications").boundingBox(),
			card(page, "Fee notifications").boundingBox(),
		]);
		expect(b.y).toBeGreaterThan(a.y + a.height - 1);
		expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
	});
});
