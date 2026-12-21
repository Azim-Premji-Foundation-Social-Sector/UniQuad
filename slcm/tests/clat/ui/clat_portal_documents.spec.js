// CLAT portal: public documents (FAQs, Admission Notification …) on the login page and under
// Helpdesk → Useful links after login.
//
// Run like clat_bulk_mail_helpdesk.spec.js: CLAT_PORTAL_TOKEN for the logged-in test (a UG
// candidate). The list is canned in most tests (page.route) so they do not depend on what the
// site has uploaded; the last test calls the real endpoints.
const { test, expect } = require("@playwright/test");

const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";
const LIST = "**/api/method/slcm.admission.clat.portal.list_public_documents*";
const PDF = Buffer.from("%PDF-1.4\n%e2e\n");

const DOCS = [
	{ id: "round:R1", title: "Admission Notification – CLAT 2027 - BA LLB - First List", description: "", level: "UG", level_label: "B.A., LL.B.", date: "2026-12-01", file_type: "pdf" },
	{ id: "doc:a", title: "Counselling FAQs", description: "Answers to the common questions.", level: "All", date: null, file_type: "pdf" },
	{ id: "doc:b", title: "B.A., LL.B. brochure", description: "", level: "UG", level_label: "B.A., LL.B.", date: null, file_type: "pdf" },
	{ id: "doc:c", title: "LL.M. fee structure", description: "<b>not html</b>", level: "PG", level_label: "LL.M.", date: null, file_type: "pdf" },
];

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

async function canned(page, docs = DOCS) {
	let asked = [];
	await page.route(LIST, (route) => {
		const level = new URL(route.request().url()).searchParams.get("level") || "";
		asked.push(level);
		const rows = level ? docs.filter((d) => d.level === "All" || d.level === level) : docs;
		route.fulfill({ json: { message: rows } });
	});
	return asked;
}

test.describe("Login page → Documents & notices", () => {
	test("lists the documents next to the login form, filters UG / PG and downloads", async ({ page }) => {
		const problems = watch(page);
		await canned(page);
		await page.route("**/api/method/slcm.admission.clat.portal.download_public_document*", (route) =>
			route.fulfill({ body: PDF, headers: { "Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="Counselling FAQs.pdf"' } }),
		);
		await page.goto("/clat-admission");

		const card = page.locator("section", { has: page.getByRole("heading", { name: "Documents & notices" }) });
		await expect(card).toBeVisible();
		await expect(page.getByRole("textbox").first()).toBeVisible(); // the login form is still there
		await expect(card.getByText("Counselling FAQs")).toBeVisible();
		await expect(card.getByText("B.A., LL.B. · 01 December 2026 · PDF")).toBeVisible();
		await expect(card.getByText("<b>not html</b>")).toBeVisible(); // text, never HTML

		// UG / PG buttons: both levels have documents
		await card.getByRole("button", { name: "LL.M." }).click();
		await expect(card.getByText("LL.M. fee structure")).toBeVisible();
		await expect(card.getByText("B.A., LL.B. brochure")).toHaveCount(0);
		await expect(card.getByText("Counselling FAQs")).toBeVisible(); // "All" stays
		await card.getByRole("button", { name: "All", exact: true }).click();
		await expect(card.getByText("B.A., LL.B. brochure")).toBeVisible();

		const link = card.getByRole("link", { name: "Download Counselling FAQs" });
		await expect(link).toHaveAttribute("href", /download_public_document\?id=doc%3Aa$/);
		const download = page.waitForEvent("download");
		await link.click();
		expect((await download).suggestedFilename()).toBe("Counselling FAQs.pdf");
		expect(problems).toEqual([]);
	});

	test("no UG / PG buttons when only one level has documents", async ({ page }) => {
		await canned(page, DOCS.filter((d) => d.level !== "PG"));
		await page.goto("/clat-admission");
		const card = page.locator("section", { has: page.getByRole("heading", { name: "Documents & notices" }) });
		await expect(card.getByText("Counselling FAQs")).toBeVisible();
		await expect(card.getByRole("group", { name: "Show documents for" })).toHaveCount(0);
	});

	test("hidden when there is nothing to show", async ({ page }) => {
		await canned(page, []);
		await page.goto("/clat-admission");
		await expect(page.getByRole("textbox").first()).toBeVisible();
		await page.waitForTimeout(500);
		await expect(page.getByRole("heading", { name: "Documents & notices" })).toHaveCount(0);
		// the login card keeps its place in the welcome band, beside the welcome text (redesign of
		// 2026-12-15: the documents are below the band, so having none leaves no gap next to the card)
		const card = await page.getByRole("heading", { name: "Candidate login" }).boundingBox();
		const welcome = await page.getByRole("heading", { name: /Welcome to the/ }).boundingBox();
		expect(card.x).toBeGreaterThan(welcome.x + welcome.width);
		expect(card.y).toBeLessThan(welcome.y + welcome.height);
		await expect(page.getByRole("heading", { name: "How admission works" })).toBeVisible();
	});

	test("a load error is shown in full with Try again", async ({ page }) => {
		let calls = 0;
		await page.route(LIST, (route) => {
			calls += 1;
			if (calls === 1) return route.fulfill({ status: 403, json: { exc_type: "PermissionError", _server_messages: JSON.stringify([JSON.stringify({ message: "Not permitted" })]) } });
			return route.fulfill({ json: { message: DOCS } });
		});
		await page.goto("/clat-admission");
		await expect(page.getByText("The documents could not be loaded")).toBeVisible();
		await expect(page.getByText("Not permitted")).toBeVisible();
		await page.getByRole("button", { name: "Try again" }).click();
		await expect(page.getByText("Counselling FAQs")).toBeVisible();
		expect(calls).toBe(2);
	});

	test("fits a 360px phone: documents below the login form, no sideways scrolling", async ({ browser }) => {
		const ctx = await browser.newContext({ viewport: { width: 360, height: 760 } });
		const page = await ctx.newPage();
		await canned(page);
		await page.goto("/clat-admission");
		await expect(page.getByRole("heading", { name: "Documents & notices" })).toBeVisible();
		const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
		expect(overflow).toBeLessThanOrEqual(0);
		await ctx.close();
	});

	test("the real endpoints: no file paths in the list, unknown ids refused", async ({ request }) => {
		const res = await request.get("/api/method/slcm.admission.clat.portal.list_public_documents");
		expect(res.ok()).toBeTruthy();
		const text = await res.text();
		expect(text).not.toContain("/files/");
		for (const id of ["doc:no-such-row", "round:no-such-round", "/private/files/x.pdf"]) {
			const bad = await request.get(`/api/method/slcm.admission.clat.portal.download_public_document?id=${encodeURIComponent(id)}`);
			expect(bad.status(), id).toBe(404);
		}
		expect((await request.post("/api/method/slcm.admission.clat.portal.list_public_documents")).status()).toBe(403);
	});
});

test.describe("Helpdesk → Useful links after login", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN (a UG candidate)");

	test("lists only the candidate's programme and All documents", async ({ page }) => {
		const problems = watch(page);
		const asked = await canned(page);
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.goto("/clat-admission/helpdesk");
		await expect(page.getByRole("heading", { name: "Documents & notices" })).toBeVisible();
		await expect(page.getByText("B.A., LL.B. brochure")).toBeVisible();
		await expect(page.getByText("Counselling FAQs")).toBeVisible();
		await expect(page.getByText("LL.M. fee structure")).toHaveCount(0);
		expect(asked).toContain("UG");
		await expect(page.getByRole("heading", { name: "Useful links" })).toBeVisible(); // the FAQ link etc. stay
		expect(problems).toEqual([]);
	});
});
