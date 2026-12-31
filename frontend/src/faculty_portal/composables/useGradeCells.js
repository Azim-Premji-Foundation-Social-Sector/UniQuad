// Edited cells of a marks sheet (Grade Sheet or Re-Exam tab). A cell is keyed
// "<kind>|<student>|<component>|<assessment_type>" and keeps what the server has (orig), what the
// faculty typed (value), a validation error and its save state. Nothing is sent until Save.
import { computed, reactive } from "vue";

/** 7.456 → "7.46", 10 → "10", null → "" (same 2-dp rounding as the server's parse_marks). */
export function fmtMark(n) {
	if (n === null || n === undefined || n === "") return "";
	const x = Number(n);
	return Number.isFinite(x) ? String(Math.round((x + Number.EPSILON) * 100) / 100) : String(n);
}

export function cellKey(kind, student, component = "", assessmentType = "") {
	return `${kind}|${student}|${component || ""}|${assessmentType || ""}`;
}

/** Error text for a typed mark, or "" when valid. Blank = clear the mark. */
export function markError(raw, max, label = "Marks") {
	const v = String(raw ?? "").trim();
	if (v === "") return "";
	if (!/^-?\d*(\.\d+)?$/.test(v) || v === "-" || v === ".") return `${label}: "${v}" is not a number.`;
	const n = Number(v);
	if (n < 0) return `${label} cannot be negative.`;
	if (max && n > Number(max)) return `${label} cannot be more than ${fmtMark(max)}.`;
	return "";
}

export function useGradeCells() {
	// key -> { kind, student, component, assessment_type, orig, value, max, label, error, state, message }
	const cells = reactive({});

	function value(key, orig) {
		return key in cells ? cells[key].value : orig;
	}

	function set(key, meta, raw) {
		const value = String(raw ?? "");
		const current = cells[key];
		const orig = current ? current.orig : meta.orig;
		if (value === orig) {
			delete cells[key];
			return;
		}
		const error = meta.numeric ? markError(value, meta.max, meta.label) : "";
		cells[key] = { ...meta, orig, value, error, state: error ? "error" : "dirty", message: error };
	}

	const dirty = computed(() => Object.entries(cells).filter(([, c]) => c.state !== "saved"));
	const invalid = computed(() => dirty.value.filter(([, c]) => c.error));

	function state(key) {
		return cells[key]?.state || "";
	}
	function message(key) {
		return cells[key]?.message || "";
	}

	function clear() {
		for (const k of Object.keys(cells)) delete cells[k];
	}

	/** Apply a save_changes result: saved cells go, failed ones stay dirty with the reason. */
	function applyResults(entries, results) {
		entries.forEach(([key], i) => {
			const r = results[i] || { ok: false, error: "Not saved." };
			if (!cells[key]) return;
			if (r.ok) delete cells[key];
			else Object.assign(cells[key], { state: "failed", message: r.error || "Not saved." });
		});
	}

	return { cells, value, set, dirty, invalid, state, message, clear, applyResults };
}
