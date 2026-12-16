// The dashboard figures' drill-down: loads the rows, then search, column filters and sort happen
// in the browser (the lists are one faculty member's classes, so they stay small).
import { computed, reactive, ref } from "vue";
import { dashboardApi } from "../services/dashboard";

export function useDrilldown() {
	const open = ref(false);
	const kind = ref("");
	const data = ref(null);
	const loading = ref(false);
	const error = ref(null);
	const search = ref("");
	const filters = reactive({});
	const sort = reactive({ key: "", dir: 1 });

	// params: extra arguments for the drill-down (e.g. { all_years: 1 } on My Courses)
	async function show(which, params) {
		kind.value = which;
		open.value = true;
		data.value = null;
		error.value = null;
		search.value = "";
		Object.keys(filters).forEach((k) => delete filters[k]);
		sort.key = "";
		loading.value = true;
		try {
			const d = await dashboardApi.drilldown(which, params);
			if (kind.value === which) data.value = d;
		} catch (err) {
			if (kind.value === which) error.value = err;
		} finally {
			if (kind.value === which) loading.value = false;
		}
	}

	const rows = computed(() => {
		const d = data.value;
		if (!d) return [];
		const q = search.value.trim().toLowerCase();
		let out = d.rows.filter((r) => {
			for (const [k, v] of Object.entries(filters)) if (v && String(r[k]) !== v) return false;
			if (!q) return true;
			return d.columns.some(
				(c) => c.type !== "button" && c.type !== "external_link" && String(r[c.key] ?? "").toLowerCase().includes(q),
			);
		});
		if (sort.key) {
			const col = d.columns.find((c) => c.key === sort.key);
			const key = col?.sort_key || sort.key;
			const numeric = ["number", "percent", "overdue"].includes(col?.type);
			out = [...out].sort((a, b) => {
				const x = a[key];
				const y = b[key];
				if (numeric) return ((Number(x) || 0) - (Number(y) || 0)) * sort.dir;
				return String(x ?? "").localeCompare(String(y ?? ""), undefined, { numeric: true }) * sort.dir;
			});
		}
		return out;
	});

	function toggleSort(key) {
		if (sort.key === key) sort.dir = -sort.dir;
		else {
			sort.key = key;
			sort.dir = 1;
		}
	}

	return { open, kind, data, loading, error, search, filters, sort, rows, show, toggleSort };
}

/** CSV of the visible rows. A cell starting with = + - @ is prefixed with ' so a spreadsheet
 *  shows it as text instead of running it as a formula. */
export function downloadCsv(title, columns, rows) {
	const cols = columns.filter((c) => c.type !== "button");
	const cell = (v) => {
		let s = v === null || v === undefined ? "" : String(v);
		if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
		return `"${s.replace(/"/g, '""')}"`;
	};
	const lines = [cols.map((c) => cell(c.label)).join(",")];
	for (const r of rows) lines.push(cols.map((c) => cell(r[c.key])).join(","));
	const blob = new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
	const a = document.createElement("a");
	const d = new Date();
	const stamp = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}`;
	a.href = URL.createObjectURL(blob);
	a.download = `${String(title || "export").replace(/[^\w-]+/g, "_")}_${stamp}.csv`;
	document.body.appendChild(a);
	a.click();
	a.remove();
	setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
