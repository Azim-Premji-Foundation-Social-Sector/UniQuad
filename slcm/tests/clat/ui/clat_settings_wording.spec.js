// Office → Settings → General → "Wording on fee documents": the text printed on the fee documents.
// - one card per text with a Standard wording / Custom badge and a preview for a recent candidate
// - Edit on an empty text starts from the standard wording; a candidate detail is inserted at the cursor
// - a broken template shows the mistake in plain words; Use standard puts the standard wording back
// - Discard: nothing is saved
//
// Run: CLAT_OFFICE_SID=<sid of a CLAT admin> npx playwright test clat_settings_wording
// No writes.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";

test.describe("Office → Settings → Wording on fee documents", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test("cards, preview, Edit, insert a detail, mistake, Use standard, Discard", async ({ page, context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		const problems = [];
		page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
		page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
		await page.goto("/clat-office/settings");

		const section = page.locator("section", { hasText: "Wording on fee documents" });
		await expect(section).toBeVisible();
		for (const label of ["Fee Receipt: note", "Fee Structure: opening paragraph", "Fee Structure: bank transfer line", "Fee Structure: note"]) {
			await expect(section.getByRole("heading", { name: label })).toBeVisible();
		}
		// the Electronic Fee Receipt has no general remarks: only each transfer's Receipt Remarks
		await expect(section.getByRole("heading", { name: "Electronic Fee Receipt: Remarks" })).toHaveCount(0);
		const card = section.locator("div.rounded-lg.border", { hasText: "Fee Structure: bank transfer line" });
		const box = card.getByRole("textbox", { name: "Fee Structure: bank transfer line" });
		// the preview shows the wording for a candidate (no raw {{ }} left)
		await expect(card.locator("p", { hasText: "Preview ·" })).toBeVisible();
		await expect(card.locator("p.text-p-sm")).not.toContainText("{{");

		if (await card.getByRole("button", { name: "Edit" }).isVisible()) {
			await card.getByRole("button", { name: "Edit" }).click();
		}
		await expect(box).toBeVisible();
		await box.fill("Remit the fee for ");
		await box.press("End");
		await section.getByRole("button", { name: "Candidate name" }).click();
		await expect(box).toHaveValue("Remit the fee for {{ candidate_name }}");
		await expect(card.getByText("Custom", { exact: true })).toBeVisible();
		await expect(card.locator("p.text-p-sm")).toContainText("Remit the fee for ");
		await expect(card.locator("p.text-p-sm")).not.toContainText("{{");

		await box.fill("Hello {{ candidate_name");
		await expect(card.locator(".text-ink-red-4")).toContainText("is not closed");

		await card.getByRole("button", { name: "Use standard" }).click();
		await expect(card.getByText("Standard wording", { exact: true })).toBeVisible();

		await page.getByRole("button", { name: "Discard" }).click();
		await expect(page.getByText("Saved", { exact: true })).toBeVisible();
		expect(problems).toEqual([]);
	});
});
