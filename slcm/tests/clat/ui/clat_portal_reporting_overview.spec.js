// CLAT portal Overview, Reporting Day notice (2026-12-28). Before reporting (Fee Paid) the Overview
// tells the candidate when and where to report, with a parent and the originals. Once the office has
// recorded the reporting (Admission Confirmed, Enrolled) it says the admission is confirmed instead,
// and no longer asks them to come to campus.
//
// Run (bench running, site on CLAT_BASE_URL, default http://127.0.0.1:8001) with portal tokens:
//   CLAT_PORTAL_TOKEN_FEE_PAID=<Fee Paid candidate> CLAT_PORTAL_TOKEN_REPORTED=<Admission Confirmed or Enrolled>
//   npx playwright test clat_portal_reporting_overview.spec.js
//   bench --site <site> execute slcm.tests.clat.session.make_portal_token --kwargs "{'admit_card_number': '<admit>'}"
// Reads only.
const { test, expect } = require("@playwright/test");

const FEE_PAID = process.env.CLAT_PORTAL_TOKEN_FEE_PAID || "";
const REPORTED = process.env.CLAT_PORTAL_TOKEN_REPORTED || "";

async function overview(page, token) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(e.message));
	await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), token);
	await page.goto("/clat-admission/overview", { waitUntil: "domcontentloaded" });
	await expect(page.getByRole("heading", { name: "Your programme" })).toBeVisible();
	return problems;
}

test.describe("Overview Reporting Day notice", () => {
	test("before reporting: when and where to report", async ({ page }) => {
		test.skip(!FEE_PAID, "set CLAT_PORTAL_TOKEN_FEE_PAID");
		const problems = await overview(page, FEE_PAID);
		await expect(page.getByText(/^Reporting Day: /)).toBeVisible();
		await expect(page.getByText(/with at least one parent and the originals of all documents/)).toBeVisible();
		await expect(page.getByText(/^Admission confirmed\. You reported on /)).toHaveCount(0);
		expect(problems).toEqual([]);
	});

	test("after reporting: admission confirmed, no request to come to campus", async ({ page }) => {
		test.skip(!REPORTED, "set CLAT_PORTAL_TOKEN_REPORTED");
		const problems = await overview(page, REPORTED);
		await expect(page.getByText(/^Admission confirmed\. You reported on /)).toBeVisible();
		await expect(page.getByText(/^Reporting Day: /)).toHaveCount(0);
		await expect(page.getByText(/with at least one parent and the originals of all documents/)).toHaveCount(0);
		await expect(page.getByText("Nothing needs your attention right now.")).toHaveCount(0);
		expect(problems).toEqual([]);
	});
});
