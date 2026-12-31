// CSV download of rows the user already loaded through permission-checked calls.
// Cells starting with = + - @ tab or CR are prefixed with ' so a spreadsheet can't run them.
const RISKY = /^[=+\-@\t\r]/;

function cell(v) {
	let s = v === null || v === undefined ? "" : String(v);
	if (RISKY.test(s)) s = `'${s}`;
	return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/** columns: [{ label, get(row) }] */
export function downloadCsv(filename, columns, rows) {
	const lines = [columns.map((c) => cell(c.label)).join(",")];
	for (const r of rows) lines.push(columns.map((c) => cell(c.get(r))).join(","));
	const blob = new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
	const a = document.createElement("a");
	a.href = URL.createObjectURL(blob);
	a.download = filename;
	a.click();
	setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
