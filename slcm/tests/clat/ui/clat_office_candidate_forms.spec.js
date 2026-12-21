// CLAT office app, candidate → Documents (2026-12-21): staff download the filled forms the candidate
// signs (admit card undertaking; Annexure-I when Class XII is Appearing), and the Birth Certificate row
// says why it is asked for. The Application Form tab shows the Class X date of birth answer.
//
// Run like clat_bulk_mail_helpdesk.spec.js, with CLAT_OFFICE_SID of an office user and
// CLAT_OFFICE_CANDIDATE: a candidate who answered No to "Is your date of birth mentioned on your
// Class X marks card?". Read-only.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const CANDIDATE = process.env.CLAT_OFFICE_CANDIDATE || "";

test.describe("Office: candidate forms on the Documents tab", () => {
	test.skip(!SID || !CANDIDATE, "set CLAT_OFFICE_SID and CLAT_OFFICE_CANDIDATE");

	test.beforeEach(async ({ context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	});

	test("Download form on the undertaking row; Birth Certificate says why", async ({ page }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
		page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
		await page.goto(`/clat-office/candidates/${CANDIDATE}?tab=documents`);

		const row = page.locator("tr", { hasText: "Undertaking: CLAT Admit Card not signed by the invigilator" });
		const link = row.getByRole("link", { name: "Download form" });
		await expect(link).toBeVisible();
		await expect(link).toHaveAttribute("href", /download_for_candidate\?candidate=.+&kind=admit_card_undertaking/);
		const download = page.waitForEvent("download");
		await link.click();
		const file = await download;
		expect(file.suggestedFilename()).toMatch(/^Admit-Card-Undertaking-\w+\.pdf$/);
		expect(require("fs").readFileSync(await file.path()).subarray(0, 4).toString()).toBe("%PDF");

		const birth = page.locator("tr", { hasText: "Birth Certificate" });
		await expect(birth.getByText("the Class X marks card does not show the date of birth")).toBeVisible();
		// only rows with a form to sign get the button
		await expect(page.locator("tr", { hasText: "Passport-size colour photograph" }).getByRole("link", { name: "Download form" })).toHaveCount(0);

		await page.goto(`/clat-office/candidates/${CANDIDATE}?tab=form`);
		await expect(page.getByText("Is your date of birth mentioned on your Class X marks card?").first()).toBeVisible();
		expect(problems).toEqual([]);
	});
});
