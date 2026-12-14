// Round → "Fill dates from D": the intervals of the 2026 notification, as the desk button
// (clat_admission_round.js). Fills only empty dates; if all are set, refills them all.
function addDays(isoDate, n) {
	const [y, m, d] = isoDate.split("-").map(Number);
	const dt = new Date(Date.UTC(y, m - 1, d + n));
	return dt.toISOString().slice(0, 10);
}

export function fillDatesFromD(doc) {
	if (!doc?.list_published_on) return null;
	const d = String(doc.list_published_on).slice(0, 10);
	const add = (n) => addDays(d, n);
	const values = {
		form_deadline: `${add(1)} 14:00:00`,
		certificate_reference_date: d,
		verification_from: add(1),
		verification_to: add(3),
		verification_closes_on: `${add(8)} 13:00:00`,
		confirmation_fee_deadline: `${add(8)} 13:00:00`,
		fee_opens_on: add(9),
	};
	const emptyOnly = Object.fromEntries(Object.entries(values).filter(([k]) => !doc[k]));
	return Object.keys(emptyOnly).length ? emptyOnly : values;
}
