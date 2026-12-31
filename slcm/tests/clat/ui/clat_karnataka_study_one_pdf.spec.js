// CLAT portal: the Karnataka Study Certificate is all the study certificates combined into one PDF
// (2026-12-21). Its Upload picks only a PDF; an image is refused before anything is sent (the server
// refuses it too). Other documents still take images.
//
// Run like clat_bulk_mail_helpdesk.spec.js, with CLAT_PORTAL_TOKEN of a candidate on a Karnataka seat
// who is still filling the form. Read-only: nothing is uploaded.
const { test, expect } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";
const KA = "Karnataka Study Certificate";
const PNG = { name: "certificate.png", mimeType: "image/png", buffer: Buffer.from("\x89PNG\r\n\x1a\n0000", "binary") };

test.describe("Karnataka Study Certificate: one PDF", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (a Karnataka-seat candidate filling the form)");

	test("guidance asks for one PDF; the picker takes only a PDF", async ({ page }) => {
		const problems = [];
		page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
		const uploads = [];
		page.on("request", (r) => r.url().includes("upload_document") && uploads.push(r.url()));
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.goto("/clat-admission/documents");

		const row = page.locator("li", { hasText: KA });
		await expect(row.getByText("Combine all your study certificates into one PDF and upload that one file.")).toBeVisible();
		const input = row.locator("input[type=file]");
		await expect(input).toHaveAttribute("accept", ".pdf");
		// another document still takes images
		await expect(page.locator("li", { hasText: "Class X Marksheet" }).locator("input[type=file]")).toHaveAttribute("accept", /\.png/);

		await input.setInputFiles(PNG);
		await expect(page.getByText("Allowed file types: pdf").first()).toBeVisible();
		expect(uploads).toEqual([]);
		expect(problems).toEqual([]);
	});
});
