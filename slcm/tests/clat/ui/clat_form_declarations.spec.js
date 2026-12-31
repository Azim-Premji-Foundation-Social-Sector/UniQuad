// CLAT portal form (2026-12-21): the admission notification's declaration texts and the LL.M. answers.
//   BA LLB: the Class XII hint (declaration by the round's deadline; marksheet for earlier years); no
//           LL.B. result question; a deceased father / mother makes that parent's mobile and email optional
//           (2026-12-28, as on the LL.M. form).
//   LL.M.:  "LL.B. result": Awaiting Result (Undertaking) hides the degree certificate choice and asks for
//           "LLB Declaration and Signed Undertaking (Annexure-I)" (with Download Annexure-I) instead of the
//           transcript; a deceased father / mother makes that parent's mobile and email optional; the
//           Class XII Marksheet row has no guidance.
//   Both:   accommodation disclaimer (BA LLB: no refund, third-party vendor; LL.M.: refund if not allotted); Address note: BA LLB University housing, LL.M. Housing Fee / Bengaluru.
//
// Run like clat_bulk_mail_helpdesk.spec.js, with two candidates still filling the form:
//   CLAT_PORTAL_TOKEN (BA LLB) and CLAT_PORTAL_TOKEN_PG (LL.M.).
// The LL.M. test saves its LL.B. answer and puts it back to Completed at the end; the parent answers are
// not saved.
const { test, expect } = require("@playwright/test");

const UG = process.env.CLAT_PORTAL_TOKEN || "";
const PG = process.env.CLAT_PORTAL_TOKEN_PG || "";
const AWAITING = "Awaiting Result (Undertaking)";
const SAVED = "Saved. The Documents list now matches your answer.";

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

async function login(page, token) {
	await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), token);
}

/** Choose an option of a frappe-ui select. */
async function choose(page, label, option) {
	await page.getByLabel(label).click();
	await page.getByRole("option", { name: option, exact: true }).click();
}

/** Whether a field's label carries the required "*". */
const required = async (page, label) => (await page.getByText(new RegExp(`^${label}`)).first().textContent()).includes("*");

test.describe("BA LLB form", () => {
	test.skip(!UG, "set CLAT_PORTAL_TOKEN (a BA LLB candidate filling the form)");

	test("Class XII hint, accommodation disclaimer, deceased parent; no LL.B. question", async ({ page }) => {
		const problems = watch(page);
		await login(page, UG);
		await page.goto("/clat-admission/form");
		const hint = page.getByText("Candidates who are yet to write their Class XII Examination or have not received their marksheet").first();
		await expect(hint).toBeVisible();
		await expect(hint).toContainText(/or earlier must submit their Class XII Marksheet\.$/);
		// Accommodation disclaimer (2026-12-28): housing fees go to a third-party vendor, no refund on withdrawal
		await expect(page.getByText("Please note that as the housing fees go to a third-party vendor, it will not be refunded in case of withdrawal.", { exact: false }).first()).toBeVisible();
		await expect(page.getByText("refunded if the University is unable to allot accommodation", { exact: false })).toHaveCount(0);
		// Address (2026-12-28): University housing for every BA LLB student, not the Bengaluru address note
		await expect(page.getByText(/^The university has arranged housing for all BA LLB \(Hons\) students/)).toBeVisible();
		await expect(page.getByText("Candidates whose CLAT Admit Card shows a Bengaluru address are not given University accommodation", { exact: false })).toHaveCount(0);
		await expect(page.getByLabel("LL.B. result")).toHaveCount(0);
		// Parents (2026-12-28, as on the LL.M. form): a deceased parent's mobile and email become optional
		await expect(page.getByText("If a parent is deceased, choose Yes above their details", { exact: false })).toBeVisible();
		expect(await required(page, "Father's mobile")).toBe(true);
		await choose(page, "Is your father deceased?", "Yes");
		expect(await required(page, "Father's mobile")).toBe(false);
		expect(await required(page, "Father's email")).toBe(false);
		expect(await required(page, "Father's name")).toBe(true);
		expect(await required(page, "Mother's mobile")).toBe(true);
		await choose(page, "Is your father deceased?", "No");
		expect(await required(page, "Father's mobile")).toBe(true);
		expect(problems).toEqual([]);
	});
});

test.describe("LL.M. form", () => {
	test.skip(!PG, "set CLAT_PORTAL_TOKEN_PG (an LL.M. candidate filling the form)");

	test.beforeEach(async ({ page }) => login(page, PG));

	test("deceased parent: that parent's mobile and email become optional", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/clat-admission/form");
		await expect(page.getByLabel("Is your father deceased?")).toBeVisible();
		// Address: LL.M. keeps the Housing Fee / Bengaluru address note, not the BA LLB housing text
		await expect(page.getByText("Candidates whose CLAT Admit Card shows a Bengaluru address are not given University accommodation", { exact: false })).toBeVisible();
		await expect(page.getByText("The university has arranged housing for all BA LLB", { exact: false })).toHaveCount(0);
		// LL.M. keeps the refund-if-not-allotted accommodation disclaimer
		await expect(page.getByText("This amount will be refunded if the University is unable to allot accommodation.").first()).toBeVisible();
		await expect(page.getByText("third-party vendor", { exact: false })).toHaveCount(0);
		expect(await required(page, "Father's mobile")).toBe(true);
		await choose(page, "Is your mother deceased?", "Yes");
		expect(await required(page, "Mother's mobile")).toBe(false);
		expect(await required(page, "Mother's email")).toBe(false);
		expect(await required(page, "Mother's name")).toBe(true);
		expect(await required(page, "Father's mobile")).toBe(true);
		await choose(page, "Is your mother deceased?", "No");
		expect(await required(page, "Mother's mobile")).toBe(true);
		expect(problems).toEqual([]);
	});

	test("LL.B. result awaited: Annexure-I instead of the transcript and certificate", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/clat-admission/form");
		await expect(page.getByText("Candidates who are yet to receive their Degree Certificate or Marksheet shall submit a Declaration").first()).toBeVisible();
		await expect(page.getByText("Final-year students, and graduates who have not yet received the degree or provisional certificate").first()).toBeVisible();
		try {
			// Start from "Completed" even if an earlier run stopped half-way.
			await choose(page, "LL.B. result", "Completed");
			await expect(page.getByLabel("Which degree certificate will you upload?")).toHaveCount(1);

			await choose(page, "LL.B. result", AWAITING);
			await expect(page.getByText(SAVED).first()).toBeVisible();
			await expect(page.getByLabel("Which degree certificate will you upload?")).toHaveCount(0);
			expect(await required(page, "LLB % / CGPA")).toBe(false);

			await page.goto("/clat-admission/documents");
			const row = page.locator("li", { hasText: "LLB Declaration and Signed Undertaking (Annexure-I)" });
			await expect(row.getByText("Required")).toBeVisible();
			const link = row.getByRole("link", { name: "Download Annexure-I" });
			await expect(link).toHaveAttribute("href", /download_annexure\?token=/);
			const download = page.waitForEvent("download");
			await link.click();
			expect((await download).suggestedFilename()).toMatch(/^Annexure-I-Undertaking-\w+\.pdf$/);
			await expect(page.locator("li", { hasText: "LLB Transcript / Consolidated Marksheets" })).toHaveCount(0);
			// Class XII Marksheet: no BA LLB guidance for LL.M.
			const xii = page.locator("li", { hasText: "Class XII Marksheet" });
			await expect(xii).toHaveCount(1);
			await expect(xii.getByText("DigiLocker")).toHaveCount(0);
			await expect(xii.getByText("previous year or earlier")).toHaveCount(0);
		} finally {
			// leave the candidate as found
			await page.goto("/clat-admission/form");
			await choose(page, "LL.B. result", "Completed");
			await expect(page.getByText(SAVED).first()).toBeVisible();
		}
		await page.goto("/clat-admission/documents");
		await expect(page.locator("li", { hasText: "LLB Transcript / Consolidated Marksheets" })).toHaveCount(1);
		expect(problems).toEqual([]);
	});
});
