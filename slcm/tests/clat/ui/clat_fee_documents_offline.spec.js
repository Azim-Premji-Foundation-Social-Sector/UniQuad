// CLAT fee wording and offline payments, end-to-end:
// - portal Fee page: "Fee Structure" and "Fee Receipt" notes, the offline payment Important Notes,
//   and a submitted payment shown as "Awaiting Approval" (orange, bigger, bold)
// - office: an open offline payment's details are editable (Administrator), Accept / Reject wait
//   for Save; the Fees tab's "Fee Structure" PDF; the Offline Payments Report's Status column labels;
//   the fee amounts editable after "Edit fee by hand" (Administrator), nothing saved
//
// Run like clat_bulk_mail_helpdesk.spec.js: CLAT_OFFICE_SID (Administrator) and CLAT_PORTAL_TOKEN.
// The portal's fee block is canned (the real get_portal_data response, with `fee` replaced), so the
// test does not depend on the candidate's stage. No writes.
const { test, expect } = require("@playwright/test");

const SID = process.env.CLAT_OFFICE_SID || "";
const TOKEN = process.env.CLAT_PORTAL_TOKEN || "";
const DATA = "**/api/method/slcm.admission.clat.portal.get_portal_data*";

const FEE = {
	status: "Due", stage_open: true, can_pay: true, can_submit_offline: true,
	total_fee: 260000, net_fee_payable: 210000, less_counselling_fee: 30000, less_confirmation_fee: 20000,
	less_financial_aid: 0, housing_fee: 0, accommodation: "No",
	components: { admission_fee: 50000, tuition_fee: 200000, refundable_deposit: 10000 },
	certificate: true, receipt: false, attempts: [],
	offline_payments: [
		{ name: "OP-1", payment_date: "2026-12-10", utr: "UTR111", amount: 210000, bank_name: "SBI", status: "Pending Verification" },
		{ name: "OP-0", payment_date: "2026-12-01", utr: "UTR000", amount: 210000, bank_name: "SBI", status: "Rejected", remarks: "Not in the statement" },
	],
};

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

test.describe("Portal → Fee", () => {
	test.skip(!TOKEN, "set CLAT_PORTAL_TOKEN");

	test("Fee Structure, Fee Receipt notes, offline Important Notes and Awaiting Approval", async ({ page }) => {
		const problems = watch(page);
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.route(DATA, async (route) => {
			const res = await route.fetch();
			const body = await res.json();
			body.message.fee = { ...FEE, ...{ receipt: false } };
			route.fulfill({ response: res, json: body });
		});
		await page.goto("/clat-admission/fee");
		await expect(page.getByRole("link", { name: "Fee Structure (PDF)" })).toBeVisible();
		await expect(page.getByText(/Fee Certificate/)).toHaveCount(0);
		// not paid yet: the amount to pay, no balance rows
		await expect(page.getByText("Net Fee payable", { exact: true })).toBeVisible();
		await expect(page.getByText("Balance Payable")).toHaveCount(0);
		// Finance's layout (2026-12-31): the fees paid to CLAT come off the Tuition fee, the working in an
		// inner Amount column; the last column adds up
		const cells = await page.locator("table").first().getByRole("row").evaluateAll((rows) => rows.map((r) => [...r.cells].map((c) => c.innerText.trim())));
		expect(cells).toEqual([
			["Particulars", "Amount", "Amount"],
			["Admission Fee - one time", "", "₹ 50,000"],
			["Tuition and Facilities fee - per annum", "", "₹ 1,50,000"],
			["Tuition and Facilities fee - per annum", "₹ 2,00,000", ""],
			["Less: Confirmation Fee paid to CLAT", "(₹ 20,000)", ""],
			["Less: Counselling Registration Fee paid to CLAT", "(₹ 30,000)", ""],
			["Housing fee - per annum", "Not opted (no Housing Fee)"],
			["Refundable Deposits - one time", "", "₹ 10,000"],
			["Total Fee payable", "", "₹ 2,10,000"],
			["Less: University Financial Aid", "", "-"],
			["Net Fee payable", "", "₹ 2,10,000"],
		]);
		// the last digit of every amount in a column ends on the same line, in brackets or not
		const ends = await page.locator("table").first().getByRole("row").evaluateAll((rows) => rows.flatMap((r) => [...r.cells].slice(1).map((cell, i) => {
			const walk = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
			for (let n = walk.nextNode(); n; n = walk.nextNode()) {
				const at = n.data.search(/\d\D*$/);
				if (at < 0 || r.cells.length < 3) continue;
				const range = document.createRange();
				range.setStart(n, at);
				range.setEnd(n, at + 1);
				return { column: i, right: range.getBoundingClientRect().right };
			}
			return null;
		}).filter(Boolean)));
		for (const column of [0, 1]) {
			const right = ends.filter((e) => e.column === column).map((e) => e.right);
			expect(right.length).toBeGreaterThan(2);
			expect(Math.max(...right) - Math.min(...right)).toBeLessThan(1);
		}
		await expect(page.getByText("Please note that this document may be used for educational loan purposes")).toBeVisible();

		await expect(page.getByText("Important Notes:")).toBeVisible();
		await expect(page.getByText(/may require 3-4 working days/)).toBeVisible();
		await expect(page.getByText(/available exclusively to candidates who have availed an educational loan/)).toBeVisible();
		await expect(page.getByText("Being checked")).toHaveCount(0);
		const awaiting = page.getByText("Awaiting Approval", { exact: true });
		await expect(awaiting).toBeVisible();
		const style = await awaiting.evaluate((el) => {
			const s = getComputedStyle(el);
			return { weight: Number(s.fontWeight), size: parseFloat(s.fontSize), color: s.color };
		});
		expect(style.weight).toBeGreaterThanOrEqual(700);
		expect(style.size).toBeGreaterThanOrEqual(14);
		expect(style.color).toBe("rgb(194, 65, 12)"); // orange
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-portal-fee.png"), fullPage: true });

		// support ticket link → Helpdesk
		await page.getByRole("link", { name: "raise a support ticket" }).click();
		await expect(page).toHaveURL(/\/clat-admission\/helpdesk$/);
		expect(problems).toEqual([]);
	});

	// Finance's check sheet (2026-12-31). The amounts per category come from the programme's fee structure
	// (test_clat_fee_finance_items.py checks which row a candidate gets).
	for (const [category, counselling, deposit, tuition, net] of [
		["General", 30000, 23700, "₹ 2,68,200", "₹ 4,38,600"],
		["SC/ST", 20000, 18800, "₹ 2,78,200", "₹ 4,43,700"],
		["OBC/BC/EWS/PwD", 20000, 23700, "₹ 2,78,200", "₹ 4,48,600"],
	]) {
		test(`Finance's check sheet: ${category}`, async ({ page }) => {
			await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
			await page.route(DATA, async (route) => {
				const res = await route.fetch();
				const body = await res.json();
				const total = 13900 + 318200 + 132800 + deposit;
				body.message.fee = {
					...FEE, total_fee: total, net_fee_payable: total - counselling - 20000, less_counselling_fee: counselling, less_confirmation_fee: 20000,
					housing_fee: 132800, accommodation: "Yes", offline_payments: [],
					components: { admission_fee: 13900, tuition_fee: 318200, housing_fee: 132800, refundable_deposit: deposit },
				};
				route.fulfill({ response: res, json: body });
			});
			await page.goto("/clat-admission/fee");
			const table = page.locator("table").first();
			await expect(table.getByRole("row", { name: /Net Fee payable/ })).toBeVisible();
			const last = await table.getByRole("row").evaluateAll((rows) => rows.map((r) => r.cells[2].innerText.trim()).filter(Boolean));
			expect(last).toEqual(["Amount", "₹ 13,900", tuition, "₹ 1,32,800", `₹ ${deposit.toLocaleString("en-IN")}`, net, "-", net]);
		});
	}

	test("an approved part payment has its own E-Receipt; a pending one has none", async ({ page }) => {
		const problems = watch(page);
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.route(DATA, async (route) => {
			const res = await route.fetch();
			const body = await res.json();
			body.message.fee = {
				...FEE,
				offline: { accepted: 100000, pending: 20000, balance: 110000, can_send: 90000 },
				offline_payments: [
					{ name: "OP-2", payment_date: "2026-12-12", utr: "UTR222", amount: 20000, bank_name: "SBI", status: "Pending Verification", receipt_number: null },
					{ name: "OP-1", payment_date: "2026-12-10", utr: "UTR111", amount: 100000, bank_name: "SBI", status: "Accepted", receipt_number: "NLS-RPT-00901" },
				],
			};
			route.fulfill({ response: res, json: body });
		});
		await page.goto("/clat-admission/fee");
		const approved = page.locator("div.rounded-4", { hasText: "UTR111" }).last();
		await expect(approved.getByText("Receipt No. NLS-RPT-00901")).toBeVisible();
		const link = approved.getByRole("link", { name: "E-Receipt" });
		await expect(link).toHaveAttribute("href", /download_receipt\?.*kind=e_receipt.*payment=OP-1/);
		await expect(approved.getByRole("link", { name: "Fee Receipt" })).toHaveCount(0); // fee not paid yet
		await expect(page.locator("div.rounded-4", { hasText: "UTR222" }).last().getByRole("link", { name: "E-Receipt" })).toHaveCount(0);
		expect(problems).toEqual([]);
	});

	test("a paid fee shows the Fee Receipt note", async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.route(DATA, async (route) => {
			const res = await route.fetch();
			const body = await res.json();
			body.message.fee = { ...FEE, status: "Paid", can_pay: false, can_submit_offline: false, receipt: true, paid_amount: 210000, paid_on: "2026-12-12 10:00:00", offline_payments: [] };
			route.fulfill({ response: res, json: body });
		});
		await page.goto("/clat-admission/fee");
		await expect(page.getByRole("link", { name: "Fee Receipt (PDF)", exact: true })).toBeVisible();
		// no payment in this history: no E-Receipt (it is offered with each payment, see below)
		await expect(page.getByRole("link", { name: "E-Receipt" })).toHaveCount(0);
		await expect(page.getByText("This document may be submitted to the bank upon disbursement of the educational loan")).toBeVisible();
		// paid: no "Pay by"; the fee, what was paid and a nil balance
		await expect(page.getByText(/^Pay by /)).toHaveCount(0);
		const table = page.locator("table").first();
		await expect(table.getByRole("row", { name: /Net Fee payable\s+₹\s?2,10,000/ })).toBeVisible();
		const paidRow = table.getByRole("row", { name: /Less: Amount Paid\s+\(₹\s?2,10,000\)/ });
		await expect(paidRow).toBeVisible();
		// the amount paid stands out: bold and a little larger than the other rows
		const paidStyle = await paidRow.locator("td").last().evaluate((el) => ({ weight: +getComputedStyle(el).fontWeight, size: parseFloat(getComputedStyle(el).fontSize) }));
		const rowSize = await table.getByRole("row", { name: /Admission Fee/ }).locator("td").last().evaluate((el) => parseFloat(getComputedStyle(el).fontSize));
		expect(paidStyle.weight).toBeGreaterThanOrEqual(600);
		expect(paidStyle.size).toBeGreaterThan(rowSize);
		await expect(table.getByRole("row", { name: /Balance Payable\s+₹\s?0/ })).toBeVisible();
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-portal-fee-paid.png"), fullPage: true });
		// a small phone: every amount, its closing bracket too, is inside the table's box (which hides what is
		// wider); the Amount Paid row is the widest
		await page.setViewportSize({ width: 360, height: 800 });
		await page.reload();
		await expect(paidRow).toBeVisible();
		const over = await table.evaluate((t) => Math.max(...[t, ...t.querySelectorAll("td, td span")].map((el) => {
			const range = document.createRange();
			range.selectNodeContents(el);
			return Math.max(el.getBoundingClientRect().right, range.getBoundingClientRect().right);
		})) - t.parentElement.getBoundingClientRect().right);
		expect(over).toBeLessThanOrEqual(0);
	});

	test("Pay button says only 'Pay' and the amount, whatever the earlier attempts", async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		const at = (status, on) => ({ reference: `PR-${on}`, on: `2026-12-${on} 10:00:00`, amount: 210000, status, payment_id: null });
		const cases = [
			[[], "Pay ₹ 2,10,000"],
			[[at("Pending", 11)], "Pay ₹ 2,10,000"], // window opened and closed: no money, not a retry
			[[at("Failed", 11)], "Pay ₹ 2,10,000"],
			[[at("Cancelled", 11)], "Pay ₹ 2,10,000"],
			[[at("Pending", 12), at("Failed", 11)], "Pay ₹ 2,10,000"], // newest decides
		];
		for (const [attempts, label] of cases) {
			await page.unrouteAll({ behavior: "ignoreErrors" });
			await page.route(DATA, async (route) => {
				const res = await route.fetch();
				const body = await res.json();
				body.message.fee = { ...FEE, offline_payments: [], attempts };
				route.fulfill({ response: res, json: body });
			});
			await page.goto("/clat-admission/fee");
			const pay = page.getByRole("button", { name: /^Pay ₹/ });
			await expect(pay, JSON.stringify(attempts.map((a) => a.status))).toHaveText(label);
		}
	});

	test("paid in parts: received, balance, and another transfer can be sent", async ({ page }) => {
		const problems = watch(page);
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.route(DATA, async (route) => {
			const res = await route.fetch();
			const body = await res.json();
			body.message.fee = {
				...FEE, status: "Pending", can_pay: false, reason: "You have paid ₹ 1,00,000 by bank transfer. Pay the balance of ₹ 1,10,000 by bank transfer too and send its details below.",
				offline: { accepted: 100000, pending: 0, balance: 110000, can_send: 110000 },
				offline_payments: [{ name: "OP-1", payment_date: "2026-12-10", utr: "UTR111", amount: 100000, bank_name: "SBI", status: "Accepted" }],
			};
			route.fulfill({ response: res, json: body });
		});
		await page.goto("/clat-admission/fee");
		const table = page.locator("table").first();
		await expect(table.getByRole("row", { name: /Less: Received by bank transfer\s+\(₹ 1,00,000\)/ })).toBeVisible();
		await expect(table.getByRole("row", { name: /Balance Payable\s+₹ 1,10,000/ })).toBeVisible();
		await expect(page.getByRole("button", { name: /^Pay ₹/ })).toHaveCount(0); // online paused
		await expect(page.getByText(/Received ₹ 1,00,000 · balance ₹ 1,10,000/)).toBeVisible();
		await expect(page.getByText("by bank transfer too and send its details below.")).toBeVisible(); // not cut off
		await page.getByRole("button", { name: "Add another bank transfer" }).click();
		await expect(page.getByLabel("Amount paid (₹)")).toHaveValue("110000");
		await expect(page.getByLabel("Transaction ID / UTR number")).toHaveValue("");
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-portal-fee-parts.png"), fullPage: true });
		expect(problems).toEqual([]);
	});

	test("University Financial Aid off the total with the amount on each component, deductions in brackets", async ({ page }) => {
		const problems = watch(page);
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.route(DATA, async (route) => {
			const res = await route.fetch();
			const body = await res.json();
			body.message.fee = {
				...FEE, total_fee: 320000, housing_fee: 60000, accommodation: "Yes", less_financial_aid: 50000, net_fee_payable: 220000,
				components: { ...FEE.components, housing_fee: 60000 }, aid: { tuition_fee: 40000, housing_fee: 10000 }, offline_payments: [],
			};
			route.fulfill({ response: res, json: body });
		});
		await page.goto("/clat-admission/fee");
		const rows = page.locator("table").first().getByRole("row");
		await expect(rows.filter({ hasText: /Net Fee payable/ })).toHaveCount(1); // allInnerTexts does not wait for the load
		const text = await rows.allInnerTexts();
		const at = (re) => text.findIndex((t) => re.test(t));
		// the aid in all comes off the total; under it, how much on each component
		await expect(rows.filter({ hasText: /Total Fee payable\s*₹\s?2,70,000/ })).toHaveCount(1);
		expect(at(/Less: University Financial Aid\s+\(₹ 50,000\)/)).toBe(at(/Total Fee payable/) + 1);
		expect(at(/on Tuition and Facilities fee\s+\(₹ 40,000\)/)).toBe(at(/Less: University Financial Aid/) + 1);
		expect(at(/on Housing fee\s+\(₹ 10,000\)/)).toBe(at(/Less: University Financial Aid/) + 2);
		await expect(rows.filter({ hasText: /Less: Confirmation Fee paid to CLAT\s*\(₹\s?20,000\)/ })).toHaveCount(1);
		await expect(rows.filter({ hasText: /Net Fee payable\s*₹\s?2,20,000/ })).toHaveCount(1);
		await expect(page.getByText(/- ₹/)).toHaveCount(0); // no minus signs: brackets
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-portal-fee-aid.png"), fullPage: true });
		expect(problems).toEqual([]);
	});

	test("receipt is in the payment history: paid online attempt and approved bank transfers", async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.route(DATA, async (route) => {
			const res = await route.fetch();
			const body = await res.json();
			body.message.fee = {
				...FEE, status: "Paid", can_pay: false, can_submit_offline: false, receipt: true, paid_amount: 210000, paid_on: "2026-12-12 10:00:00",
				attempts: [{ reference: "PR-2", on: "2026-12-12 10:00:00", amount: 210000, status: "Paid", payment_id: "pay_ABC" }, { reference: "PR-1", on: "2026-12-11 10:00:00", amount: 210000, status: "Failed", payment_id: null }],
				offline_payments: [
					{ name: "OP-9", payment_date: "2026-12-01", utr: "UTR900", amount: 210000, bank_name: "HDFC", status: "Rejected", remarks: "Not in the statement" },
					{ name: "OP-8", payment_date: "2026-12-02", utr: "UTR800", amount: 2000, bank_name: "HDFC", status: "Accepted", receipt_number: "NLS-RPT-T8" },
				],
			};
			route.fulfill({ response: res, json: body });
		});
		await page.goto("/clat-admission/fee");
		// 2026-12-29: the fee table has a Particulars / Amount header
		await expect(page.getByRole("columnheader", { name: "Particulars" })).toBeVisible();
		// an approved transfer's row has its E-Receipt only (the Fee Receipt is the button above)
		const transfer = page.locator("div.rounded-4", { hasText: "UTR UTR800" });
		await expect(transfer.getByRole("link", { name: "E-Receipt" })).toBeVisible();
		await expect(transfer.getByRole("link", { name: "Fee Receipt" })).toHaveCount(0);
		const history = page.locator("table").nth(1);
		await expect(history.getByRole("row", { name: /Paid.*pay_ABC.*Fee Receipt/ })).toBeVisible();
		await expect(history.getByRole("link", { name: "Fee Receipt" })).toHaveCount(1); // not on the failed attempt
		await expect(history.getByRole("link", { name: "Fee Receipt" })).toHaveAttribute("href", /download_receipt.*kind=receipt/);
		// bank transfers stay listed once paid, without the notes or the form
		await expect(page.getByRole("heading", { name: "Bank transfers" })).toBeVisible();
		await expect(page.getByText("Important Notes:")).toHaveCount(0);
		await expect(page.getByRole("button", { name: /bank transfer details/ })).toHaveCount(0);
		await expect(page.getByRole("link", { name: "Fee Structure (PDF)" })).toBeVisible(); // paid or not
	});

	test("a short payment shows what is still to pay", async ({ page }) => {
		await page.addInitScript((t) => sessionStorage.setItem("clat_portal_session", t), TOKEN);
		await page.route(DATA, async (route) => {
			const res = await route.fetch();
			const body = await res.json();
			body.message.fee = { ...FEE, status: "Paid", can_pay: false, can_submit_offline: false, receipt: true, paid_amount: 200000, paid_on: "2026-12-12 10:00:00", offline_payments: [] };
			route.fulfill({ response: res, json: body });
		});
		await page.goto("/clat-admission/fee");
		await expect(page.locator("table").first().getByRole("row", { name: /Balance Payable\s+₹\s?10,000/ })).toBeVisible();
	});
});

test.describe("Office", () => {
	test.skip(!SID, "set CLAT_OFFICE_SID");

	test.beforeEach(async ({ context, baseURL }) => {
		await context.addCookies([{ name: "sid", value: SID, url: baseURL }]);
	});

	test("Fees tab: Fee Structure PDF; fee amounts editable after Edit fee by hand", async ({ page }) => {
		const problems = watch(page);
		const res = await page.request.get('/api/v2/document/CLAT Admission Candidate?fields=["name"]&filters=[["total_fee",">",0],["university_fee_status","!=","Paid"]]&limit=1');
		const [cand] = (await res.json()).data || [];
		test.skip(!cand, "needs an unpaid candidate with a fee");
		await page.goto(`/clat-office/candidates/${cand.name}?tab=fees`);
		await expect(page.getByRole("link", { name: "Fee Structure" })).toBeVisible();
		await expect(page.getByRole("link", { name: "Fee Certificate" })).toHaveCount(0);

		const tuition = page.getByRole("spinbutton", { name: "Tuition and Facilities fee - per annum" });
		await expect(tuition).toHaveCount(0); // read-only until ticked: shown as text
		await page.getByLabel("Edit fee by hand").check();
		await expect(tuition).toBeEditable();
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-office-fee-edit.png"), fullPage: true });
		expect(problems).toEqual([]); // not saved: the test leaves the record as it was
	});

	test("Offline payment: Administrator edits the details; Accept / Reject wait for Save", async ({ page }) => {
		const problems = watch(page);
		const res = await page.request.get('/api/v2/document/CLAT Offline Payment?fields=["name","utr"]&filters=[["status","=","Pending Verification"]]&limit=1');
		const [ofp] = (await res.json()).data || [];
		test.skip(!ofp, "needs a Pending Verification offline payment");
		await page.goto(`/clat-office/records/offline-payments/${ofp.name}`);
		await expect(page.getByText("View only", { exact: true })).toHaveCount(0);
		await expect(page.getByRole("button", { name: "Delete" })).toHaveCount(0);
		const utr = page.getByLabel("Transaction ID / UTR Number");
		await expect(utr).toBeEditable();
		await expect(page.getByRole("button", { name: "Accept" })).toBeEnabled();
		await utr.fill(`${ofp.utr}X`);
		await expect(page.getByRole("button", { name: "Accept" })).toBeDisabled();
		await expect(page.getByRole("button", { name: "Reject" })).toBeDisabled();
		await expect(page.getByText("Save the changes to accept or reject")).toBeVisible();
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-office-ofp-edit.png"), fullPage: true });
		await page.getByRole("button", { name: "Discard" }).click(); // nothing saved
		await expect(page.getByRole("button", { name: "Accept" })).toBeEnabled();
		expect(problems).toEqual([]);
	});

	test("Offline payment: an accepted one can still be corrected; a rejected one can't", async ({ page }) => {
		const problems = watch(page);
		const get = async (status) => {
			const r = await page.request.get(`/api/v2/document/CLAT Offline Payment?fields=["name"]&filters=[["status","=","${status}"]]&limit=1`);
			return ((await r.json()).data || [])[0];
		};
		const accepted = await get("Accepted");
		test.skip(!accepted, "needs an Accepted offline payment");
		await page.goto(`/clat-office/records/offline-payments/${accepted.name}`);
		const utr = page.getByLabel("Transaction ID / UTR Number");
		await expect(utr).toBeEditable();
		await expect(page.getByLabel("Name of the Bank")).toBeEditable();
		await expect(page.getByRole("button", { name: "Accept" })).toHaveCount(0); // already decided
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-office-ofp-accepted-edit.png"), fullPage: true });
		const rejected = await get("Rejected");
		if (rejected) {
			await page.goto(`/clat-office/records/offline-payments/${rejected.name}`);
			await expect(page.getByText("Transaction ID / UTR Number")).toBeVisible();
			await expect(page.getByLabel("Transaction ID / UTR Number")).toHaveCount(0); // shown as text
		}
		expect(problems).toEqual([]);
	});

	test("Accept says whether the transfer completes the fee or is a part payment", async ({ page }) => {
		const res = await page.request.get('/api/v2/document/CLAT Offline Payment?fields=["name","amount","candidate"]&filters=[["status","=","Pending Verification"],["utr","like","E2EPART%"]]&limit=1');
		const [ofp] = (await res.json()).data || [];
		test.skip(!ofp, "needs the E2EPART pending transfer (see the spec header)");
		await page.goto(`/clat-office/records/offline-payments/${ofp.name}`);
		await page.getByRole("button", { name: "Accept" }).click();
		const dialog = page.getByRole("dialog");
		await expect(dialog).toContainText("This is a part payment:");
		await expect(dialog).toContainText("stays due and the candidate can send the next transfer");
		await expect(dialog.getByText("Send the fee received mail")).toHaveCount(0); // no mail for a part
		await page.screenshot({ path: require("path").join(require("os").tmpdir(), "clat-office-accept-part.png") });
		await dialog.getByRole("button", { name: "Cancel" }).click(); // nothing accepted
	});

	test("Offline Payments list: no New; ticked rows can not be edited or deleted in bulk", async ({ page }) => {
		await page.goto("/clat-office/records/offline-payments");
		await expect(page.getByRole("heading", { name: "Offline Payments" })).toBeVisible();
		await expect(page.getByRole("button", { name: /New Offline Payment/ })).toHaveCount(0);
		// ticking is for Export and Approve or reject (2026-12-31)
		await page.getByRole("checkbox", { name: "Select all on this page" }).click();
		await expect(page.getByText(/^\d+ selected$/)).toBeVisible();
		await expect(page.getByRole("button", { name: /^(Edit field|Delete)$/ })).toHaveCount(0);
	});

	test("Offline Payments: Approve from Excel dialog (download, upload, preview)", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/clat-office/records/offline-payments");
		await page.getByRole("button", { name: "Approve from Excel" }).click();
		const dialog = page.getByRole("dialog");
		await expect(dialog.getByText("Approve bank transfers from Excel")).toBeVisible();
		const dl = dialog.getByRole("link", { name: "Download transfers awaiting approval" });
		await expect(dl).toHaveAttribute("href", /offline_bulk\.download_offline_review_sheet/);
		const res = await page.request.get(await dl.getAttribute("href"));
		expect(res.status()).toBe(200);
		expect(res.headers()["content-disposition"] || "").toContain(".xlsx");
		await expect(dialog.getByRole("button", { name: "Preview" })).toBeDisabled(); // no file yet
		await dialog.getByRole("button", { name: "Close", exact: true }).last().click();
		expect(problems).toEqual([]);
	});

	test("Offline Payments Report: Status shows Awaiting Approval / Approved / Rejected", async ({ page }) => {
		const res = await page.request.get(
			"/api/method/frappe.desk.query_report.run?report_name=CLAT%20Offline%20Payments&filters=%7B%7D",
		);
		const result = (await res.json()).message.result || [];
		for (const r of result) if (r.status) expect(["Awaiting Approval", "Approved", "Rejected"]).toContain(r.status);
		await page.goto("/clat-office/reports/offline-payments");
		await expect(page.getByText("Status", { exact: true }).first()).toBeVisible();
	});
});
