// CLAT end-to-end: the office sets a known portal password with no mail, from the Desk form
// (Portal → Set Portal Password), the Desk list (CLAT Bulk Actions → Set Portal Password) and the
// staff app (More actions → Set portal password); the candidate then logs in with it.
//
// Run (bench running, site on CLAT_BASE_URL, default http://127.0.0.1:8001):
//   cd apps/slcm/slcm/tests/clat/ui
//   CLAT_OFFICE_SID=<sid> CLAT_PW_A=<candidate name> CLAT_PW_B=<another candidate name> npx playwright test clat_set_portal_password
// The sid must be a user with write on the candidate's permlevel 1 (e.g. Administrator):
//   bench --site <site> execute slcm.tests.student_portal.session.make_sid --kwargs "{'user': 'Administrator'}"
// This test WRITES: it changes both candidates' portal passwords (use test candidates).
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const A = process.env.CLAT_PW_A || "";
const B = process.env.CLAT_PW_B || "";
const API = "/api/method/";

async function admitOf(request, name) {
	const r = await request.get(`${API}frappe.client.get_value`, {
		params: { doctype: "CLAT Admission Candidate", filters: JSON.stringify({ name }), fieldname: "admit_card_number" },
	});
	return (await r.json()).message.admit_card_number;
}

/** The candidate portal accepts this password (a fresh, cookie-less Guest request). */
async function expectPortalLogin(playwright, baseURL, admit, password) {
	const guest = await playwright.request.newContext({ baseURL });
	const r = await guest.post(`${API}slcm.admission.clat.portal.login`, { form: { admit_card_number: admit, password } });
	expect(r.status(), `portal login ${admit}`).toBe(200);
	const token = (await r.json()).message.token;
	expect(token).toBeTruthy();
	await guest.post(`${API}slcm.admission.clat.portal.logout`, { form: { token } });
	await guest.dispose();
}

async function fillDeskPassword(dialog, pwd, confirm) {
	await dialog.locator('[data-fieldname="new_password"] input').fill(pwd);
	await dialog.locator('[data-fieldname="confirm_password"] input').fill(confirm);
}

test.describe("Set portal password (no mail)", () => {
	test.skip(!SID || !A || !B, "set CLAT_OFFICE_SID, CLAT_PW_A and CLAT_PW_B");
	test.describe.configure({ mode: "serial" });

	test.beforeEach(async ({ context, baseURL, page }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
		page.on("pageerror", (e) => { throw e; });
	});

	test("Desk form: mismatch is refused, then the password is set", async ({ page, playwright, baseURL }) => {
		await page.goto(`/app/clat-admission-candidate/${encodeURIComponent(A)}`);
		await page.getByRole("button", { name: "Portal" }).click();
		await page.getByRole("menuitem", { name: "Set Portal Password", exact: true }).click();
		const dialog = page.locator(".modal.show").filter({ hasText: "Set Portal Password" });
		await fillDeskPassword(dialog, "Desk2027x", "Desk2027y");
		await dialog.getByRole("button", { name: "Set Password" }).click();
		await expect(page.locator(".modal.show").filter({ hasText: "Passwords do not match" })).toBeVisible();
		await page.locator(".modal.show").filter({ hasText: "Passwords do not match" }).getByRole("button", { name: "Close" }).click();
		await fillDeskPassword(dialog, "Desk2027x", "Desk2027x");
		await dialog.getByRole("button", { name: "Set Password" }).click();
		await expect(page.getByText("Portal password set. No mail was sent.")).toBeVisible();
		await expectPortalLogin(playwright, baseURL, await admitOf(page.request, A), "Desk2027x");
	});

	test("Desk list: one password for the ticked candidates", async ({ page, playwright, baseURL }) => {
		await page.goto(`/app/clat-admission-candidate?name=${encodeURIComponent(JSON.stringify(["in", [A, B]]))}`);
		for (const name of [A, B]) {
			const row = page.locator(".list-row-container").filter({ has: page.locator(`[data-name="${name}"]`) });
			await row.locator(".list-row-checkbox").check();
		}
		await page.getByRole("button", { name: "CLAT Bulk Actions" }).click();
		await page.getByRole("menuitem", { name: "Set Portal Password (no mail)…" }).click();
		const dialog = page.locator(".modal.show").filter({ hasText: "Set Portal Password · 2 candidate(s)" });
		await fillDeskPassword(dialog, "Bulk2027x", "Bulk2027x");
		await dialog.getByRole("button", { name: "Set for 2" }).click();
		await expect(page.getByText("Password set for 2. No mail was sent.")).toBeVisible();
		await expectPortalLogin(playwright, baseURL, await admitOf(page.request, A), "Bulk2027x");
		await expectPortalLogin(playwright, baseURL, await admitOf(page.request, B), "Bulk2027x");
	});

	test("Staff app: More actions → Set portal password", async ({ page, playwright, baseURL }) => {
		await page.goto(`/clat-office/candidates/${encodeURIComponent(B)}`);
		await page.getByRole("button", { name: "More actions" }).click();
		await page.getByRole("menuitem", { name: "Set portal password", exact: true }).click();
		const dialog = page.getByRole("dialog");
		const boxes = dialog.locator('input[type="password"]');
		await boxes.nth(0).fill("Office2027x");
		await boxes.nth(1).fill("Office2027y");
		await dialog.getByRole("button", { name: "Set password" }).click();
		await expect(dialog).toContainText("The passwords do not match.");
		await boxes.nth(1).fill("Office2027x");
		await dialog.getByRole("button", { name: "Set password" }).click();
		await expect(page.getByText("Portal password set. No mail was sent.")).toBeVisible();
		await expectPortalLogin(playwright, baseURL, await admitOf(page.request, B), "Office2027x");
	});
});
