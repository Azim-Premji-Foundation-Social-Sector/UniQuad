// Pure helpers of the Home area pages.

/** 125000 → "₹1,25,000" (Indian grouping, no paise unless there are any) */
export function inr(value) {
	const n = Number(value || 0);
	return `₹${n.toLocaleString("en-IN", { maximumFractionDigits: n % 1 ? 2 : 0 })}`;
}

/** "Today" / "Yesterday" / "N days ago" (under a week, as before), else "" */
export function daysAgo(n) {
	if (n === 0) return "Today";
	if (n === 1) return "Yesterday";
	return n > 1 && n < 7 ? `${n} days ago` : "";
}

/** Expiry line of an active announcement, or "" */
export function expiryLabel(daysLeft, expiryFmt) {
	if (daysLeft === null || daysLeft === undefined) return "";
	if (daysLeft === 0) return "Expires today";
	if (daysLeft === 1) return "Expires tomorrow";
	if (daysLeft <= 7) return `Expires in ${daysLeft} days`;
	return `Until ${expiryFmt}`;
}

// Passbook uploads: PDF / JPG / PNG up to 5 MB (same rule as the server's _claim_passbook_file)
const PASSBOOK_EXT = /\.(pdf|jpe?g|png)$/i;
export const PASSBOOK_MAX = 5 * 1024 * 1024;

/** Why a chosen passbook file can't be used, or "" */
export function passbookError(file) {
	if (!file) return "";
	if (!PASSBOOK_EXT.test(file.name)) return "Passbook must be a PDF, JPG or PNG file";
	if (file.size > PASSBOOK_MAX) return "Passbook file must be 5 MB or smaller";
	return "";
}

export const IFSC_RE = /^[A-Z0-9]{11}$/;
