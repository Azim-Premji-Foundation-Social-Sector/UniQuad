// CLAT portal: the first visit no longer asks for the date of birth. The candidate enters the admit
// card and gets a set-password link at the email registered with CLAT; the date of birth is asked
// in the admission form instead ("As given in your CLAT admit card.").
//
// Run like clat_bulk_mail_helpdesk.spec.js: CLAT_PORTAL_TOKEN for the logged-in test (a candidate).
// The login endpoints are stubbed (page.route) so no candidate's password changes; the last test
// calls the real link endpoint with an admit card that is not on any list.
const { test, expect } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";
const M = "**/api/method/slcm.admission.clat.portal.";
const REPLY = "If this admit card is on the CLAT allotment list, we have sent a link to set your password to the email registered with CLAT.";

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

test.describe("First visit → emailed link", () => {
	test("asks only the admit card, emails the link, then waits before sending again", async ({ page }) => {
		const problems = watch(page);
		const sentBodies = [];
		await page.route(M + "check_admit_card*", (route) => route.fulfill({ json: { message: { next: "first" } } }));
		await page.route(M + "request_first_login_link*", (route) => {
			sentBodies.push(route.request().postData() || "");
			route.fulfill({ json: { message: REPLY } });
		});
		await page.route(M + "first_login*", (route) => route.fulfill({ status: 404, json: {} }));
		await page.goto("/clat-admission");

		await page.getByLabel("CLAT Admit Card Number").fill("270000999");
		await page.getByRole("button", { name: "Continue" }).click();

		await expect(page.getByText("Set up your login")).toBeVisible();
		await expect(page.getByText("270000999")).toBeVisible();
		await expect(page.getByText(/date of birth/i)).toHaveCount(0); // no DOB step any more
		await expect(page.locator("select")).toHaveCount(0);

		await page.getByRole("button", { name: "Email me the link" }).click();
		await expect(page.getByRole("alert")).toContainText("we have sent a link to set your password");
		// the whole reply shows (frappe-ui's Alert cuts a long title to one line)
		await expect(page.getByText("Check your email")).toBeVisible();
		const reply = page.getByText(REPLY);
		await expect(reply).toBeVisible();
		expect(await reply.evaluate((el) => el.scrollWidth <= el.clientWidth && getComputedStyle(el).textOverflow !== "ellipsis")).toBe(true);
		const again = page.getByRole("button", { name: /Send again in \d+s/ });
		await expect(again).toBeVisible();
		await expect(again).toBeDisabled();
		expect(sentBodies).toHaveLength(1);
		expect(sentBodies[0]).toContain("270000999");
		expect(sentBodies[0]).not.toMatch(/date_of_birth|dob/i);

		// "Change" goes back to the admit card step and clears the wait
		await page.getByRole("button", { name: "Change" }).click();
		await expect(page.getByLabel("CLAT Admit Card Number")).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("the mailed link opens the set-password step", async ({ page }) => {
		const problems = watch(page);
		const asked = [];
		await page.route(M + "reset_password*", (route) => {
			asked.push(route.request().postData() || "");
			route.fulfill({ status: 417, json: { exc_type: "ValidationError", _server_messages: JSON.stringify([JSON.stringify({ message: "This link has expired." })]) } });
		});
		await page.goto("/clat-admission?reset=e2e-token");

		await expect(page.getByText("Set your password", { exact: true }).first()).toBeVisible();
		await page.getByRole("textbox", { name: /^New password/ }).fill("short");
		await page.getByRole("textbox", { name: /^Confirm new password/ }).fill("short");
		await page.getByRole("button", { name: "Set password and continue" }).click();
		await expect(page.getByRole("alert")).toContainText("at least 8 characters");
		expect(asked).toHaveLength(0); // checked in the browser first

		await page.getByRole("textbox", { name: /^New password/ }).fill("Passw0rd123");
		await page.getByRole("textbox", { name: /^Confirm new password/ }).fill("Passw0rd123");
		await page.getByRole("button", { name: "Set password and continue" }).click();
		await expect(page.getByRole("alert")).toContainText("expired");
		expect(asked).toHaveLength(1);
		expect(asked[0]).toContain("e2e-token");
		expect(problems).toEqual([]);
	});

	test("the real endpoint gives the same reply for an admit card that is not listed", async ({ request }) => {
		const r = await request.post("/api/method/slcm.admission.clat.portal.request_first_login_link", {
			form: { admit_card_number: "199999999" },
		});
		expect(r.status()).toBe(200);
		expect((await r.json()).message).toContain("If this admit card is on the CLAT allotment list");
		const old = await request.post("/api/method/slcm.admission.clat.portal.first_login", {
			form: { admit_card_number: "199999999", date_of_birth: "2007-01-01", new_password: "Passw0rd123" },
		});
		expect(old.ok()).toBeFalsy(); // the date-of-birth login is gone
	});
});

test.describe("Admission form → date of birth", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (a candidate)");

	test("asks the date of birth as given in the CLAT admit card", async ({ page }) => {
		const problems = watch(page);
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.goto("/clat-admission");
		await expect(page.getByText("As given in your CLAT admit card.")).toBeVisible();
		await expect(page.getByText("Date of birth", { exact: false }).first()).toBeVisible();
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "slcm-clat-e2e", "form-dob.png"), fullPage: true });
		expect(problems).toEqual([]);
	});
});
