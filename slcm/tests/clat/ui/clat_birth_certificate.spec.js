// CLAT portal: "Is your date of birth mentioned on your Class X marks card?" (2026-12-21). Some state
// boards leave the date of birth off the Class X marks card; a No makes the Birth Certificate a
// required document, a Yes drops it. The answer is saved at once, so the Documents tab follows.
//
// Run (bench running, site on CLAT_BASE_URL, default http://127.0.0.1:8001), with a UG candidate who
// is still filling the form (Allotted / Form Sent) and has set a portal password:
//   cd apps/slcm/slcm/tests/clat/ui
//   CLAT_PORTAL_TOKEN=<token> npx playwright test clat_birth_certificate.spec.js
//   bench --site <site> execute slcm.tests.clat.session.make_portal_token --kwargs "{'admit_card_number': '<admit>'}"
// Real reads and writes: the test leaves the candidate's answer at Yes.
const { test, expect } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";
const QUESTION = "Is your date of birth mentioned on your Class X marks card?";

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

/** Answer the question: a native <select> or a frappe-ui select (a combobox with options). */
async function answer(page, value) {
	const field = page.getByLabel(QUESTION);
	if ((await field.evaluate((el) => el.tagName)) === "SELECT") await field.selectOption(value);
	else {
		await field.click();
		await page.getByRole("option", { name: value, exact: true }).click();
	}
	await expect(page.getByText("Saved. The Documents list now matches your answer.").last()).toBeVisible();
}

async function documentRow(page) {
	await page.goto("/clat-admission/documents");
	return page.locator("li", { hasText: "Birth Certificate" });
}

test.describe("Birth Certificate follows the Class X date of birth answer", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (a UG candidate filling the form)");

	test.beforeEach(async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
	});

	test("asked under Personal details, after the date of birth, with the hint", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/clat-admission/form");
		const dob = page.getByText(/^Date of birth/).first();
		const question = page.getByText(QUESTION).first(); // the label also carries the required "*"
		await expect(question).toBeVisible();
		const [a, b] = [await dob.boundingBox(), await question.boundingBox()];
		expect(b.y).toBeGreaterThanOrEqual(a.y); // after the date of birth
		await expect(page.getByText("If No, upload your Birth Certificate under Documents.").first()).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("No: the Birth Certificate is required; Yes: it goes away", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/clat-admission/form");
		await answer(page, "No");
		let row = await documentRow(page);
		await expect(row).toHaveCount(1);
		await expect(row.getByText("Required")).toBeVisible();
		await expect(row.getByText("Only if your date of birth is not mentioned on your Class X marks card.")).toBeVisible();
		// right after the Class X Marksheet
		const names = await page.locator("li span.text-base-medium").allTextContents();
		expect(names[names.indexOf("Birth Certificate") - 1]).toBe("Class X Marksheet");

		await page.goto("/clat-admission/form");
		await answer(page, "Yes");
		row = await documentRow(page);
		await expect(page.getByText("Class X Marksheet").first()).toBeVisible();
		await expect(row).toHaveCount(0);
		expect(problems).toEqual([]);
	});
});
