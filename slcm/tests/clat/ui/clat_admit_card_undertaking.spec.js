// CLAT portal: the undertaking for a CLAT Admit Card not signed by the invigilator (2026-12-21). The
// Documents tab offers it filled with the candidate's name and admit card number: a "Download
// undertaking" button on its row and a link in the note under the admit card (while uploads are open).
//
// Run (bench running, site on CLAT_BASE_URL, default http://127.0.0.1:8001), with a candidate who is
// still filling the form (Allotted / Form Sent) and has set a portal password:
//   cd apps/slcm/slcm/tests/clat/ui
//   CLAT_PORTAL_TOKEN=<token> npx playwright test clat_admit_card_undertaking.spec.js
//   bench --site <site> execute slcm.tests.clat.session.make_portal_token --kwargs "{'admit_card_number': '<admit>'}"
// Read-only: nothing is uploaded.
const { test, expect } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";
const ROW = "Undertaking: CLAT Admit Card not signed by the invigilator";

test.describe("Admit card undertaking download", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (a candidate filling the form)");

	test("the row's button and the admit card note download the filled undertaking", async ({ page }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
		page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.goto("/clat-admission/documents");

		const row = page.locator("li", { hasText: ROW });
		const button = row.getByRole("link", { name: "Download undertaking" });
		await expect(button).toBeVisible();
		await expect(button).toHaveAttribute("href", /download_admit_card_undertaking\?token=/);
		let download = page.waitForEvent("download");
		await button.click();
		let file = await download;
		expect(file.suggestedFilename()).toMatch(/^Admit-Card-Undertaking-\w+\.pdf$/);
		const bytes = require("fs").readFileSync(await file.path());
		expect(bytes.subarray(0, 4).toString()).toBe("%PDF");

		// the note under the admit card links the same file (no "template will be shared" fallback)
		const note = page.getByText("kindly download"); // the row guidance says "not signed" too
		await expect(note).toBeVisible();
		await expect(page.getByText("The template will be shared by the Admissions Office")).toHaveCount(0);
		download = page.waitForEvent("download");
		await note.getByRole("link", { name: "this undertaking" }).click();
		file = await download;
		expect(file.suggestedFilename()).toMatch(/^Admit-Card-Undertaking-\w+\.pdf$/);

		// only the Annexure-I row and this row carry a download button
		await expect(page.getByRole("link", { name: "Download undertaking" })).toHaveCount(1);
		expect(problems).toEqual([]);
	});
});
