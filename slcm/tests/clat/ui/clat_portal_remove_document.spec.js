// CLAT portal, Documents (2026-12-22): a candidate can take a wrong upload back with Remove (asked
// first). The file is not deleted: it moves to the office's Earlier Uploads. LL.M. candidates see no
// "DigiLocker copy accepted for counselling." under the Class X Marksheet (it is for BA LLB).
//
// Run (bench running, site on CLAT_BASE_URL, default http://127.0.0.1:8001), with an LL.M. candidate
// who is still filling the form (Allotted / Form Sent) and has set a portal password:
//   cd apps/slcm/slcm/tests/clat/ui
//   CLAT_PORTAL_TOKEN=<token> npx playwright test clat_portal_remove_document.spec.js
//   bench --site <site> execute slcm.tests.clat.session.make_portal_token --kwargs "{'admit_card_number': '<admit>'}"
// Real reads and writes on "Any other relevant document" (optional): it ends with nothing uploaded.
const { test, expect } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";
const OTHER = "Any other relevant document";
// the smallest PDF the server's checks accept (starts with %PDF)
const PDF = Buffer.from("%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Count 0/Kids[]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n");

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

const row = (page, name) => page.locator("li", { hasText: name });

test.describe("Remove an uploaded document; LL.M. Class X note", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (an LL.M. candidate filling the form)");

	test.beforeEach(async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
	});

	test("LL.M.: no DigiLocker note under the Class X Marksheet", async ({ page }) => {
		await page.goto("/clat-admission/documents");
		const x = row(page, "Class X Marksheet");
		await expect(x).toBeVisible();
		await expect(x).not.toContainText("DigiLocker");
	});

	test("upload, Remove asks first, Cancel keeps it, Remove takes it off", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/clat-admission/documents");
		const other = row(page, OTHER);
		const remove = other.getByRole("button", { name: "Remove" });
		// start clean if an earlier run stopped half-way
		if (await remove.count()) {
			await remove.click();
			await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
			await expect(other.getByRole("button", { name: "Upload" })).toBeVisible();
		}
		await expect(remove).toHaveCount(0); // nothing uploaded: nothing to remove

		await other.locator("input[type=file]").setInputFiles({ name: "other.pdf", mimeType: "application/pdf", buffer: PDF });
		await expect(other.getByText("Uploaded", { exact: true })).toBeVisible();
		await expect(remove).toBeVisible();
		// Remove sits beside View and Replace, on the same row
		const [r, v] = [await remove.boundingBox(), await other.getByRole("link", { name: "View" }).or(other.getByRole("button", { name: "View" })).first().boundingBox()];
		expect(Math.abs(r.y - v.y)).toBeLessThan(4);

		await remove.click();
		const dialog = page.getByRole("dialog");
		await expect(dialog).toContainText("Remove this document?");
		await dialog.getByRole("button", { name: "Cancel" }).click();
		await expect(other.getByText("Uploaded", { exact: true })).toBeVisible(); // still there

		await remove.click();
		await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
		await expect(page.getByText("Removed.").last()).toBeVisible();
		await expect(other.getByText("Uploaded", { exact: true })).toHaveCount(0);
		await expect(remove).toHaveCount(0);
		await expect(other.getByRole("button", { name: "Upload" })).toBeVisible();

		// the page agrees after a reload (the server took it off)
		await page.reload();
		await expect(row(page, OTHER).getByRole("button", { name: "Upload" })).toBeVisible();
		expect(problems).toEqual([]);
	});
});
