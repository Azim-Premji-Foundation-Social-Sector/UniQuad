// Shared by the two CLAT apps: clat_portal (candidates) and clat_office (staff).
// Display helpers (Indian formats, as the notices).
const asDate = (d) => new Date(String(d).replace(" ", "T"));

export const fmtDate = (d) =>
	d ? asDate(d).toLocaleDateString("en-IN", { day: "2-digit", month: "long", year: "numeric" }) : "";
export const fmtDT = (d) =>
	d
		? asDate(d).toLocaleString("en-IN", { day: "2-digit", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" })
		: "";
export const fmtShort = (d) =>
	d ? new Date(`${String(d).slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short" }) : "";
/** "5 minutes ago", "3 days ago" (Helpdesk's activity times); the full date for anything older than a month */
export function timeAgo(d) {
	if (!d) return "";
	const secs = Math.round((Date.now() - asDate(d).getTime()) / 1000);
	if (secs < 45) return "just now";
	const steps = [[60, "minute"], [24, "hour"], [30, "day"]];
	let n = secs / 60;
	for (const [size, unit] of steps) {
		if (n < size) {
			const v = Math.max(1, Math.round(n));
			return `${v} ${unit}${v === 1 ? "" : "s"} ago`;
		}
		n /= size;
	}
	return fmtDate(d);
}
export const money = (v) => "₹ " + Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });
// Short rupee amount for cards (₹ 1.07 Cr, ₹ 18.9 L); the full amount goes in a tooltip
// unit: "L" or "Cr" to put several amounts in one unit side by side (see moneyUnit)
export const moneyShort = (v, unit = "") => {
	const n = Number(v || 0);
	if (!n) return "₹ 0";
	if (unit === "Cr") return `₹ ${(n / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 2 })} Cr`;
	if (unit === "L") return `₹ ${(n / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 1 })} L`;
	if (Math.abs(n) >= 1e7) return `₹ ${(n / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 2 })} Cr`;
	if (Math.abs(n) >= 1e5) return `₹ ${(n / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 2 })} L`;
	return money(n);
};
// One unit for amounts shown together: lakh when the largest is from 1 lakh to 100 crore
export const moneyUnit = (...amounts) => {
	const top = Math.max(0, ...amounts.map((a) => Math.abs(Number(a || 0))));
	return top >= 1e9 ? "Cr" : top >= 1e5 ? "L" : "";
};

function to12(t) {
	if (!t) return "";
	const [hh, mm] = String(t).split(":").map(Number);
	return `${hh % 12 || 12}:${String(mm).padStart(2, "0")} ${hh < 12 ? "am" : "pm"}`;
}
export const interviewTime = (i) => (i.start && i.end ? `${to12(i.start)} – ${to12(i.end)}` : i.time || "-");

/** A link from the office (meeting link) is used only when it is a plain https URL. */
export const safeHttps = (u) => typeof u === "string" && /^https:\/\/[^\s<>"']+$/.test(u);
/** Help links set in CLAT Admission Settings: http(s) only. */
export const safeHttp = (u) => typeof u === "string" && /^https?:\/\/[^\s<>"']+$/.test(u);

/** Read a picked file as a data URL (the upload endpoints take base64). */
export function readAsDataUrl(file) {
	return new Promise((resolve, reject) => {
		const reader = new FileReader();
		reader.onload = () => resolve(reader.result);
		reader.onerror = () => reject(new Error("The file could not be read. Please choose it again."));
		reader.readAsDataURL(file);
	});
}

/** Check a picked file against the portal's allowed types and size; "" when fine. */
export function fileProblem(file, upload) {
	const ext = (file.name.split(".").pop() || "").toLowerCase();
	if (!upload.types.includes(ext)) return "Allowed file types: " + upload.types.join(", ");
	if (file.size > upload.max_mb * 1024 * 1024) return `The file must be smaller than ${upload.max_mb} MB.`;
	return "";
}
