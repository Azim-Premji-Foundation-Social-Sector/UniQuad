// CLAT end-to-end: a document verifier ticks several uploaded documents and verifies them together.
// Run like clat_bulk_mail_helpdesk.spec.js, plus CLAT_BULK_CANDIDATE=<a candidate with at least
// three uploaded documents still To verify>. This test WRITES: it verifies two of them, then undoes it.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const CANDIDATE = process.env.CLAT_BULK_CANDIDATE || "";
// a row's box ("Tick Class X Marksheet to verify"), not the header's ("Tick every document to verify")
const ROW_BOX = /^Tick (?!every document).* to verify$/;

test.describe("Candidate → Documents → Verify selected", () => {
	test.skip(!SID || !CANDIDATE, "set CLAT_OFFICE_SID and CLAT_BULK_CANDIDATE");

	test("tick two documents, verify them together, the third stays To verify", async ({ page, context, baseURL }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		await page.goto(`/clat-office/candidates/${encodeURIComponent(CANDIDATE)}?tab=documents`);

		const verifySelected = page.getByRole("button", { name: /^Verify selected/ });
		await expect(verifySelected).toBeDisabled();
		const boxes = page.getByRole("checkbox", { name: ROW_BOX });
		const before = await boxes.count();
		expect(before).toBeGreaterThanOrEqual(3);

		// header box ticks all, a second click clears
		const all = page.getByRole("checkbox", { name: "Tick every document to verify" });
		await all.check();
		await expect(page.getByText(`${before} of ${before} to verify ticked`)).toBeVisible();
		await all.uncheck();

		await boxes.nth(0).check();
		await boxes.nth(1).check();
		await expect(verifySelected).toHaveText(/Verify selected \(2\)/);
		await verifySelected.click();
		await expect(page.getByRole("dialog")).toContainText("Verify 2 documents?");
		await page.getByRole("dialog").getByRole("button", { name: "Verify", exact: true }).click();

		await expect(page.getByText("2 documents verified.")).toBeVisible();
		await expect(page.getByRole("checkbox", { name: ROW_BOX })).toHaveCount(before - 2);
		await expect(page.getByRole("button", { name: "Undo" })).toHaveCount(2);

		// put the record back as it was
		for (let i = 0; i < 2; i++) {
			await page.getByRole("button", { name: "Undo" }).first().click();
			await expect(page.getByRole("button", { name: "Undo" })).toHaveCount(1 - i);
		}
		await expect(page.getByRole("checkbox", { name: ROW_BOX })).toHaveCount(before);
		expect(problems).toEqual([]);
	});
});
