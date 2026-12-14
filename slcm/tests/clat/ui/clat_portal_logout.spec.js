// CLAT portal: Log out asks first. Cancel / Esc keep the candidate signed in, unsaved form changes
// are warned about, repeated clicks open one popup, and Log out ends the session.
//
// Run like clat_bulk_mail_helpdesk.spec.js: CLAT_PORTAL_TOKEN (a candidate whose form is still open).
// The logout endpoint is stubbed (page.route), so the token stays valid for other tests.
const { test, expect } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

test.describe("Log out confirmation", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (a candidate)");

	test("asks before logging out", async ({ page }) => {
		const problems = watch(page);
		const logoutCalls = [];
		await page.route("**/api/method/slcm.admission.clat.portal.logout*", (route) => {
			logoutCalls.push(route.request().postData() || "");
			route.fulfill({ json: { message: null } });
		});
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.goto("/clat-admission");
		const logOut = page.locator("header").getByRole("button", { name: "Log out" });
		await expect(logOut).toBeVisible();
		await expect(page.getByText("ADMISSION PROGRESS", { exact: false }).first()).toBeVisible(); // the record has loaded

		const popup = page.getByRole("dialog");

		// Cancel keeps the session
		await logOut.click();
		await expect(popup).toBeVisible();
		await expect(popup.getByText("Log out?")).toBeVisible();
		await expect(popup.getByText(/not saved/)).toHaveCount(0); // nothing typed yet: no false warning
		if (process.env.CLAT_SHOTS) await page.screenshot({ path: `${process.env.CLAT_SHOTS}/logout.png` });
		await popup.getByRole("button", { name: "Cancel" }).click();
		await expect(popup).toHaveCount(0);
		await expect(logOut).toBeVisible();

		// Esc keeps the session, and the button opens the popup again afterwards
		await logOut.click();
		await expect(popup).toBeVisible();
		await page.keyboard.press("Escape");
		await expect(popup).toHaveCount(0);

		// clicking again opens no second popup (the open popup hides the header from role queries,
		// so the extra clicks go to the button element itself)
		await logOut.click();
		const raw = page.locator("header button.clat-topbtn");
		await raw.dispatchEvent("click");
		await raw.dispatchEvent("click");
		await expect(popup).toHaveCount(1);
		await popup.getByRole("button", { name: "Cancel" }).click();
		await expect(popup).toHaveCount(0);
		expect(logoutCalls).toHaveLength(0);

		// an unsaved form change is warned about
		await page.goto("/clat-admission/form");
		const editable = page.locator("main textarea:not([disabled])").first(); // Address
		if (await editable.count()) {
			await editable.fill(`${(await editable.inputValue()) || ""} x`);
			await logOut.click();
			await expect(popup.getByText(/not saved/)).toBeVisible();
			if (process.env.CLAT_SHOTS) await page.screenshot({ path: `${process.env.CLAT_SHOTS}/logout-unsaved.png` });
			await popup.getByRole("button", { name: "Cancel" }).click();
			await expect(popup).toHaveCount(0);
		}

		// Log out ends the session
		await logOut.click();
		await popup.getByRole("button", { name: "Log out" }).click();
		await expect(popup).toHaveCount(0);
		await expect(page.getByText("You have logged out.")).toBeVisible();
		await expect(page.getByLabel("CLAT Admit Card Number")).toBeVisible();
		await expect(logOut).toHaveCount(0);
		expect(logoutCalls).toHaveLength(1);
		expect(await page.evaluate(() => sessionStorage.getItem("clat_portal_session"))).toBeNull();

		expect(problems).toEqual([]);
	});
});
