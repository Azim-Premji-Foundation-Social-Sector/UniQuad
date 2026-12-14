// CLAT end-to-end: the staff app's bulk mail (Candidates → tick → Send mail) and the candidate
// portal's Helpdesk tab (list, raise a ticket, read the thread, reply).
//
// Run (bench running, site on CLAT_BASE_URL, default http://127.0.0.1:8001):
//   cd apps/slcm/slcm/tests/clat/ui
//   CLAT_OFFICE_SID=<sid> CLAT_PORTAL_TOKEN=<token> npx playwright test
// Get them on a developer-mode site:
//   bench --site <site> execute slcm.tests.student_portal.session.make_sid --kwargs "{'user': 'Administrator'}"
//   bench --site <site> execute slcm.tests.clat.session.make_portal_token --kwargs "{'admit_card_number': '<admit>'}"
// The office tests need at least two candidates on the Candidates list.
//
// Writes are answered with canned responses (page.route): no mail is queued and no ticket is
// created. Reads (candidate list, templates, mail preview, the candidate's tickets) are real.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";

/** Choose an option of a frappe-ui select (a combobox with a list of options, not a native <select>). */
async function pick(page, combobox, option) {
	await combobox.click();
	const item = typeof option === "number" ? page.getByRole("option").nth(option) : page.getByRole("option", { name: option, exact: true });
	const text = (await item.textContent()).trim();
	await item.click();
	return text;
}

/** Fail the test on any uncaught exception or 5xx response. */
function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

// ── Staff app: bulk mail ─────────────────────────────────────────────────────

test.describe("Candidates → Send mail", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test.beforeEach(async ({ context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	});

	test("pick a template, attach a file, preview and send to the ticked candidates", async ({ page }) => {
		const problems = watch(page);
		let sent = null;
		await page.route("**/api/method/upload_file", (route) =>
			route.fulfill({ json: { message: { file_url: "/private/files/e2e_notice.pdf" } } }),
		);
		await page.route("**/api/v2/method/slcm.admission.clat.bulk_mail.send_bulk_mail", async (route) => {
			sent = route.request().postDataJSON();
			await route.fulfill({ json: { data: { done: sent.names.length, failed: [] } } });
		});

		await page.goto("/clat-office/candidates");
		const mailButton = page.getByRole("button", { name: "Send mail" });
		await expect(mailButton).toBeEnabled(); // also with nothing ticked: recipients are added in the dialog

		const boxes = page.getByRole("checkbox", { name: /^Select (?!all)/ });
		await expect(boxes.nth(1)).toBeVisible();
		await boxes.nth(0).check();
		await boxes.nth(1).check();
		await mailButton.click();

		const dialog = page.getByRole("dialog", { name: /Send mail to 2 candidates/ });
		await expect(dialog).toBeVisible();
		const send = dialog.getByRole("button", { name: "Send to 2" });
		await expect(send).toBeDisabled(); // no subject / text yet

		// a template fills the subject and the text; the preview renders it for a ticked candidate
		const templateSelect = dialog.getByRole("combobox", { name: "Mail template" });
		const chosen = await pick(page, templateSelect, 1); // the first real template
		await expect(templateSelect).toContainText(chosen);
		await expect(dialog.getByLabel("Subject")).not.toHaveValue("");
		await expect(dialog.getByText(/^Subject: /)).toBeVisible({ timeout: 15_000 });

		await dialog.locator('input[type="file"]').setInputFiles({
			name: "notice.pdf",
			mimeType: "application/pdf",
			buffer: Buffer.from("%PDF-1.4\n%e2e\n"),
		});
		await expect(dialog.getByText("notice.pdf")).toBeVisible();

		// a changed subject is sent for this mail only
		await dialog.getByLabel("Subject").fill("E2E: an update for {{ doc.candidate_name }}");
		await expect(send).toBeEnabled();
		await send.click();
		await expect(dialog.getByText(/Send this mail with 1 attachment to 2 candidates\?/)).toBeVisible();
		await dialog.getByRole("button", { name: "Send now" }).click();
		await expect(dialog.getByText("Sent to 2 candidates.")).toBeVisible();

		expect(sent.names).toHaveLength(2);
		expect(sent.subject).toBe("E2E: an update for {{ doc.candidate_name }}");
		expect(sent.attachments).toEqual(["/private/files/e2e_notice.pdf"]);
		expect(sent.template).toMatch(/^CLAT - /);
		expect(sent.body.length).toBeGreaterThan(0);
		expect(problems).toEqual([]);
	});

	test("with nothing ticked: add candidates by name, admit card or round, and remove them", async ({ page }) => {
		const problems = watch(page);
		let sent = null;
		await page.route("**/api/v2/method/slcm.admission.clat.bulk_mail.send_bulk_mail", async (route) => {
			sent = route.request().postDataJSON();
			await route.fulfill({ json: { data: { done: sent.names.length, failed: [] } } });
		});
		// two real candidates to search for
		const res = await page.request.get('/api/v2/document/CLAT Admission Candidate?limit=2&order_by=clat_rank asc&fields=["name","candidate_name","admit_card_number"]');
		const [a, b] = (await res.json()).data;

		await page.goto("/clat-office/candidates");
		await page.getByRole("button", { name: "Send mail" }).click();
		const dialog = page.getByRole("dialog", { name: "Send mail" });
		await expect(dialog.getByText("No candidates yet.")).toBeVisible();
		await expect(dialog.getByText("Add candidates to see the mail as they get it.")).toBeVisible();

		const search = dialog.getByRole("combobox", { name: "Add a candidate" });
		await search.fill(a.candidate_name);
		await dialog.getByRole("option", { name: new RegExp(a.admit_card_number) }).click();
		await search.fill(b.admit_card_number);
		await expect(dialog.getByRole("option", { name: new RegExp(b.admit_card_number) })).toBeVisible();
		await search.press("Enter"); // keyboard: the first match
		await expect(page.getByRole("dialog", { name: "Send mail to 2 candidates" })).toBeVisible();

		await dialog.getByRole("button", { name: `Remove ${a.candidate_name} (${a.admit_card_number})` }).click();
		await expect(page.getByRole("dialog", { name: "Send mail to 1 candidate" })).toBeVisible();

		// a whole round; candidates already in the list are not added twice
		await pick(page, dialog.getByRole("combobox", { name: "Or a whole round" }), 0);
		await dialog.getByRole("button", { name: "Add all" }).click();
		await expect(dialog.getByRole("button", { name: `Remove ${a.candidate_name} (${a.admit_card_number})` })).toBeVisible();

		await dialog.getByLabel("Subject").fill("E2E: hello {{ doc.candidate_name }}");
		await dialog.locator("textarea").first().fill("<p>Dear {{ doc.candidate_name | e }}</p>");
		await expect(dialog.getByText(/^Subject: E2E: hello/)).toBeVisible({ timeout: 15_000 });
		const sendButton = dialog.getByRole("button", { name: /^Send to \d+$/ });
		const n = Number((await sendButton.textContent()).match(/\d+/)[0]);
		await sendButton.click();
		await dialog.getByRole("button", { name: "Send now" }).click();
		await expect(dialog.getByText(new RegExp(`Sent to ${n} candidate`))).toBeVisible();
		expect(new Set(sent.names).size).toBe(n);
		expect(sent.names).toContain(a.name);
		expect(sent.names).toContain(b.name);
		expect(problems).toEqual([]);
	});

	test("Enter right after typing never acts on the previous search's results", async ({ page }) => {
		// regression: stale results let Enter remove the candidate just added
		const res = await page.request.get('/api/v2/document/CLAT Admission Candidate?limit=2&order_by=clat_rank asc&fields=["name","candidate_name","admit_card_number"]');
		const [a, b] = (await res.json()).data;
		await page.goto("/clat-office/candidates");
		await page.getByRole("button", { name: "Send mail" }).click();
		const dialog = page.getByRole("dialog", { name: "Send mail" });
		const search = dialog.getByRole("combobox", { name: "Add a candidate" });
		await search.fill(a.admit_card_number);
		await expect(dialog.getByRole("option", { name: new RegExp(a.admit_card_number) })).toBeVisible();
		await search.press("Enter");
		await search.fill(b.admit_card_number);
		await search.press("Enter"); // before the new results arrive
		await expect(dialog.getByRole("button", { name: `Remove ${a.candidate_name} (${a.admit_card_number})` })).toBeVisible();
		await expect(dialog.getByRole("option", { name: new RegExp(b.admit_card_number) })).toBeVisible();
		await search.press("Enter");
		await expect(page.getByRole("dialog", { name: "Send mail to 2 candidates" })).toBeVisible();
		// Remove all empties the list and blocks sending
		await dialog.getByRole("button", { name: "Remove all" }).click();
		await expect(dialog.getByText("No candidates yet.")).toBeVisible();
		await expect(page.getByRole("dialog", { name: "Send mail" }).getByRole("button", { name: /^Send to/ })).toBeDisabled();
	});

	test("a template syntax mistake blocks sending", async ({ page }) => {
		await page.goto("/clat-office/candidates");
		await page.getByRole("checkbox", { name: /^Select (?!all)/ }).first().check();
		await page.getByRole("button", { name: "Send mail" }).click();
		const dialog = page.getByRole("dialog", { name: /Send mail to 1 candidate/ });
		await dialog.getByLabel("Subject").fill("Hello");
		await dialog.locator("textarea").first().fill("<p>Dear {{ doc.candidate_name </p>");
		await expect(dialog.getByText(/Mail text: line 1/)).toBeVisible({ timeout: 15_000 });
		await expect(dialog.getByRole("button", { name: "Send to 1" })).toBeDisabled();
	});
});

// ── Candidate portal: Helpdesk ───────────────────────────────────────────────

const THREAD = {
	name: "999001",
	subject: "Fee receipt not received",
	issue: "Fee and Payment",
	created: "2026-12-14 10:00:00",
	status: "Replied",
	category: "Paused",
	label: "Waiting for your reply",
	can_reply: true,
	messages: [
		{ id: "m1", from_office: false, author: "You", at: "2026-12-14 10:00:00", text: "I paid on Monday.", files: [] },
		{
			id: "m2",
			from_office: true,
			author: "Admissions Office",
			at: "2026-12-14 11:00:00",
			// shown as text, never as HTML
			text: "<b>Please</b> send the UTR number.",
			files: [{ id: "f1", name: "fee_note.pdf" }],
		},
	],
};

test.describe("Portal → Helpdesk", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN");

	test.beforeEach(async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
	});

	test("raise a ticket, read the office's answer and reply", async ({ page }) => {
		const problems = watch(page);
		let created = null;
		let replied = null;
		await page.route("**/api/method/slcm.admission.clat.portal.create_ticket", async (route) => {
			created = route.request().postDataJSON();
			await route.fulfill({ json: { message: { ticket: THREAD.name } } });
		});
		await page.route("**/api/method/slcm.admission.clat.portal.get_ticket?*", (route) =>
			route.fulfill({ json: { message: THREAD } }),
		);
		await page.route("**/api/method/slcm.admission.clat.portal.reply_ticket", async (route) => {
			replied = route.request().postDataJSON();
			await route.fulfill({ json: { message: { ticket: THREAD.name } } });
		});

		await page.goto("/clat-admission/helpdesk");
		await expect(page.getByRole("link", { name: /Helpdesk/ })).toHaveAttribute("aria-current", "page");
		await expect(page.getByRole("heading", { name: "Helpdesk" })).toBeVisible();

		await page.getByRole("button", { name: "New ticket" }).click();
		await expect(page.getByRole("heading", { name: "Raise a ticket" })).toBeVisible();
		await page.getByRole("button", { name: "Raise ticket" }).click();
		expect(created).toBeNull(); // an empty form is not sent

		await pick(page, page.getByRole("combobox", { name: /What is your question about/ }), "Fee and Payment");
		await page.getByRole("textbox", { name: /^Subject/ }).fill(THREAD.subject);
		await page.getByRole("textbox", { name: /^Your question/ }).fill("I paid on Monday.");
		await page.locator('input[type="file"]').setInputFiles({
			name: "proof.pdf",
			mimeType: "application/pdf",
			buffer: Buffer.from("%PDF-1.4\n%e2e\n"),
		});
		await page.getByRole("button", { name: "Raise ticket" }).click();

		await expect(page).toHaveURL(/\/clat-admission\/helpdesk\/999001$/);
		expect(created.issue).toBe("Fee and Payment");
		expect(created.files).toHaveLength(1);
		expect(created.files[0].filename).toBe("proof.pdf");
		expect(created.files[0].filedata).toMatch(/^data:application\/pdf;base64,/);

		await expect(page.getByText("Waiting for your reply")).toBeVisible();
		await expect(page.getByText("<b>Please</b> send the UTR number.")).toBeVisible();
		await expect(page.getByRole("link", { name: "fee_note.pdf" })).toHaveAttribute(
			"href",
			/download_attachment\?token=.+&ticket=999001&file=f1/,
		);

		await page.getByRole("textbox", { name: /^Your reply/ }).fill("UTR 1234567890");
		await page.getByRole("button", { name: "Send reply" }).click();
		await expect(page.getByText("Your reply was sent.")).toBeVisible();
		expect(replied).toMatchObject({ ticket: "999001", message: "UTR 1234567890", files: [] });

		await page.getByRole("button", { name: "All tickets" }).click();
		await expect(page).toHaveURL(/\/clat-admission\/helpdesk$/);
		expect(problems).toEqual([]);
	});

	test("a closed ticket has no reply box", async ({ page }) => {
		await page.route("**/api/method/slcm.admission.clat.portal.get_ticket?*", (route) =>
			route.fulfill({ json: { message: { ...THREAD, can_reply: false, category: "Closed", label: "Closed" } } }),
		);
		await page.goto("/clat-admission/helpdesk/999001");
		await expect(page.getByText(/This ticket is closed/)).toBeVisible();
		await expect(page.getByRole("textbox", { name: /^Your reply/ })).toHaveCount(0);
	});

	test("another candidate's ticket is not shown", async ({ page }) => {
		await page.goto("/clat-admission/helpdesk/1"); // real call: not this candidate's ticket
		await expect(page.getByText("This ticket was not found.")).toBeVisible();
	});

	test("Help is part of Helpdesk: no Help tab, old link redirects, links shown", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/clat-admission/help");
		await expect(page).toHaveURL(/\/clat-admission\/helpdesk$/);
		await expect(page.getByRole("heading", { name: "Helpdesk" })).toBeVisible();
		await expect(page.getByRole("link", { name: /^Help$/ })).toHaveCount(0);
		await expect(page.getByRole("heading", { name: "Useful links" })).toBeVisible();
		await expect(page.locator('a[href^="mailto:"]').last()).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("fits a 360px phone without sideways scrolling", async ({ browser }) => {
		const ctx = await browser.newContext({ viewport: { width: 360, height: 760 } });
		const page = await ctx.newPage();
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.goto("/clat-admission/helpdesk");
		await expect(page.getByRole("heading", { name: "Helpdesk" })).toBeVisible();
		const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
		expect(overflow).toBeLessThanOrEqual(0);
		await ctx.close();
	});
});
