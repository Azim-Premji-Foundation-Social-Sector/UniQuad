// The University Fee in Finance's layout (2026-12-31), for the candidate portal's Fee page and the office's
// Fees tab: one list of rows, so both always show the same table (drawn by FeeTable.vue).
import { money } from "./format";

// a deduction, as Finance writes it: the amount in brackets
export const less = (v) => `(${money(v)})`;

const TUITION = "Tuition and Facilities fee - per annum";
const BIG = "text-base-semibold sm:text-lg-semibold";
const sum = (...v) => v.reduce((a, x) => a + (Number(x) || 0), 0);

/**
 * fee: { admission, tuition, confirmation, counselling, housing, housingText, deposit, net, aid, aidTuition,
 *   aidHousing, paid, received }. Amounts as stored (tuition: the full fee, before the fees paid to CLAT;
 *   net: after them and the aid). An amount left undefined (the user can't read it) has no row.
 * inputs: { admission: fieldname, ... } for the amounts being typed (office only).
 *
 * A row: { key, label, value | text, inner, input, innerInput, indent, sub, total, strong, highlight,
 *   valueClass }. The `value` column adds up to the fee; `inner` shows how a value was worked out.
 */
export function feeRows(fee, inputs = {}) {
	const out = [];
	const has = (k) => fee[k] !== undefined;
	const amount = (key, label) => has(key) && out.push({ key, label, value: money(fee[key]), input: inputs[key] });
	const inner = (key, label, value) => out.push({ key, label, inner: value, innerInput: inputs[key], indent: true, sub: true });

	amount("admission", "Admission Fee - one time");
	if (has("tuition")) {
		// paid to CLAT already: taken off the Tuition fee, with the working under it
		const clatFees = sum(fee.confirmation, fee.counselling);
		out.push({ key: "tuition-net", label: TUITION, value: money(sum(fee.tuition) - clatFees) });
		if (clatFees || inputs.tuition) {
			inner("tuition", TUITION, money(fee.tuition));
			if (fee.confirmation || inputs.confirmation) inner("confirmation", "Less: Confirmation Fee paid to CLAT", less(fee.confirmation));
			if (fee.counselling || inputs.counselling) inner("counselling", "Less: Counselling Registration Fee paid to CLAT", less(fee.counselling));
		}
	}
	// a Housing Fee is charged only with accommodation (or when the office set the fee by hand): else say why
	if (has("housing") && !fee.housing && fee.housingText && !inputs.housing) {
		out.push({ key: "housing", label: "Housing fee - per annum", text: fee.housingText });
	} else amount("housing", "Housing fee - per annum");
	amount("deposit", "Refundable Deposits - one time");
	if (!has("net")) return out;

	// University Financial Aid (called University Scholarship before): a waiver on Tuition and Housing
	out.push(
		{ key: "total", label: "Total Fee payable", value: money(sum(fee.net, fee.aid)), indent: true, total: true },
		{ key: "aid", label: "Less: University Financial Aid", value: fee.aid ? less(fee.aid) : "-", indent: true },
	);
	if (fee.aid && fee.aidTuition) inner("aid-tuition", "on Tuition and Facilities fee", less(fee.aidTuition));
	if (fee.aid && fee.aidHousing) inner("aid-housing", "on Housing fee", less(fee.aidHousing));

	const received = fee.received || 0;
	const open = !fee.paid && received <= 0;
	out.push({
		key: "net", label: "Net Fee payable", value: money(fee.net), indent: true, total: true,
		...(open ? { highlight: "bg-clat-accent-soft", valueClass: `${BIG} text-clat-accent` } : {}),
	});
	if (open) return out;
	// paid, or part paid by bank transfer: what was received and what is left (whole rupees, so paise
	// rounding never shows a balance of ₹0.00x)
	const balance = Math.max(Math.round((fee.net || 0) - received), 0);
	out.push(
		fee.paid
			? { key: "paid", label: "Less: Amount Paid", value: less(received), indent: true, strong: true, highlight: "bg-surface-green-1", valueClass: `${BIG} text-ink-green-7` }
			: { key: "received", label: "Less: Received by bank transfer", value: less(received), indent: true },
		{
			key: "balance", label: "Balance Payable", value: money(balance), indent: true, total: true,
			highlight: balance > 0 ? "bg-clat-accent-soft" : "",
			valueClass: `${BIG} ${balance > 0 ? "text-clat-accent" : "text-ink-green-7"}`,
		},
	);
	return out;
}

/** The classes of a row's label (and of its amounts, unless it has a valueClass). */
export const rowTone = (r) =>
	r.strong ? `${BIG} text-ink-gray-9`
		: r.total ? "text-sm-semibold sm:text-base-semibold text-ink-gray-9"
			: r.sub ? "text-p-xs sm:text-p-sm text-ink-gray-6" : "text-ink-gray-8";
