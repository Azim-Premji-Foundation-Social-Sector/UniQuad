// CLAT end-to-end: verifier teams are kept on the CLAT Programme (Programmes → Verifier teams) and every
// round of the programme uses them unless the round lists its own people (Round → Verifiers tab).
// Run like clat_bulk_mail_helpdesk.spec.js (needs CLAT_OFFICE_SID of an office user and a round).
// The last test sets a programme's Document Verifiers through the API and puts the old list back.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const ROUND = "CLAT Admission Round";
const PROGRAMME = "CLAT Programme";

async function firstRound(page) {
	const res = await page.request.get(`/api/v2/document/${ROUND}?fields=["name","clat_programme"]&order_by=creation desc&limit=1`);
	return ((await res.json()).data || [])[0];
}

async function csrf(page) {
	await page.goto("/clat-office");
	return page.evaluate(() => window.csrf_token || (window.frappe && window.frappe.csrf_token) || "");
}

test.describe("Programme verifier teams", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test.beforeEach(async ({ context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	});

	test("the programme page has the three team lists", async ({ page }) => {
		const round = await firstRound(page);
		test.skip(!round, "needs a CLAT Admission Round");
		const problems = [];
		page.on("pageerror", (e) => problems.push(e.message));
		await page.goto(`/clat-office/records/programmes/${encodeURIComponent(round.clat_programme)}`);
		await expect(page.getByText("Verifier teams", { exact: true })).toBeVisible();
		for (const label of ["Interview Verifiers", "Document Verifiers", "Correction Reviewers"]) {
			await expect(page.getByText(label, { exact: true }).first()).toBeVisible();
		}
		expect(problems).toEqual([]);
	});

	test("the round's Verifiers tab says where each team comes from", async ({ page }) => {
		const round = await firstRound(page);
		test.skip(!round, "needs a CLAT Admission Round");
		const res = await page.request.get(`/api/method/slcm.admission.clat.verifiers.get_verifier_board?round_name=${encodeURIComponent(round.name)}`);
		const board = (await res.json()).message;
		const text = { round: "this round's own list", programme: "from the programme", "": "No team set" };

		await page.goto(`/clat-office/rounds/${encodeURIComponent(round.name)}?tab=verifiers`);
		await expect(page.getByText("Teams for this round only (optional)")).toBeVisible();
		for (const kind of ["interview", "document"]) {
			await expect(page.getByText(text[board.team_source[kind]]).first()).toBeVisible();
		}
	});

	test("a programme team shows on its round, and the round's verifier list follows it", async ({ page }) => {
		const round = await firstRound(page);
		test.skip(!round, "needs a CLAT Admission Round");
		const own = await page.request.get(`/api/v2/document/${ROUND}/${encodeURIComponent(round.name)}`);
		test.skip(((await own.json()).data.document_verifier_team || []).length > 0, "the round has its own Document Verifiers");

		const url = `/api/v2/document/${PROGRAMME}/${encodeURIComponent(round.clat_programme)}`;
		const before = (await (await page.request.get(url)).json()).data.document_verifier_team || [];
		const token = await csrf(page);
		const put = (team) =>
			page.request.put(url, { headers: { "X-Frappe-CSRF-Token": token }, data: { document_verifier_team: team.map((r) => ({ user: r.user })) } });
		try {
			expect((await put([{ user: "Administrator" }])).ok()).toBeTruthy();
			await page.goto(`/clat-office/rounds/${encodeURIComponent(round.name)}?tab=verifiers`);
			await expect(page.getByText("from the programme").first()).toBeVisible();
			await expect(page.getByRole("link", { name: round.clat_programme, exact: true }).first()).toBeVisible();
			// the programme's Document Verifier is listed in the workload table (one row)
			const row = page.locator("tr", { hasText: "Administrator" });
			await row.first().scrollIntoViewIfNeeded();
			await expect(row).toHaveCount(1);
			await expect(row.first()).toBeVisible();
		} finally {
			await put(before);
		}
	});
});
