// Grades view: the grade sheet of one course + term + exam plan, its Re-Exam & Improvement tab,
// edits (useGradeCells), Save Changes (one save_changes request), Submit / Draft and Calculate.
import { computed, reactive, ref } from "vue";
import { gradesApi } from "../services/grades";
import { cellKey, fmtMark, useGradeCells } from "./useGradeCells";

// Columns of a sheet row a cell kind writes to
const ENTRY_FIELD = { mark: "marks", deduction: "revaluation_marks", reexam: "marks" };

export function useGradeSheet() {
	const sel = reactive({ course: "", academic_term: "", exam_plan: "" });
	const data = ref(null); // { info, columns, students, stats }
	const loading = ref(false);
	const error = ref(null);
	const reexam = ref(null); // { columns, students, edit_block, max_total }
	const reexamLoading = ref(false);
	const reexamError = ref(null);
	const sheetCells = useGradeCells();
	const reexamCells = useGradeCells();
	const saving = reactive({ sheet: false, reexam: false });
	const status = reactive({ sheet: null, reexam: null }); // { kind, text }

	const info = computed(() => data.value?.info || null);
	const canEdit = computed(() => !!info.value && !info.value.edit_block && !info.value.view_block && !!info.value.exam_plan);

	let seq = 0;
	async function load() {
		const mine = ++seq;
		loading.value = true;
		error.value = null;
		reexam.value = null;
		sheetCells.clear();
		reexamCells.clear();
		status.sheet = status.reexam = null;
		try {
			const d = await gradesApi.sheet(sel);
			if (mine !== seq) return;
			data.value = d;
			sel.exam_plan = d.info.exam_plan || "";
		} catch (e) {
			if (mine === seq) {
				data.value = null;
				error.value = e;
			}
		} finally {
			if (mine === seq) loading.value = false;
		}
	}

	async function loadReexam() {
		reexamLoading.value = true;
		reexamError.value = null;
		try {
			reexam.value = await gradesApi.reexam(sel);
		} catch (e) {
			reexamError.value = e;
		} finally {
			reexamLoading.value = false;
		}
	}

	function reset() {
		seq++;
		data.value = null;
		reexam.value = null;
		error.value = null;
		loading.value = false;
		sheetCells.clear();
		reexamCells.clear();
	}

	/** The string a sheet cell shows (edited value, else the stored one). */
	function sheetValue(kind, s, col) {
		const key = cellKey(kind, s.student, col?.component, col?.assessment_type);
		return sheetCells.value(key, origOf(kind, s, col));
	}
	function origOf(kind, s, col) {
		if (kind in ENTRY_FIELD) return fmtMark(s.entries?.[col.key]?.[ENTRY_FIELD[kind]]);
		if (kind === "improvement") return fmtMark(s.improvement_marks);
		if (kind === "grade") return s.grade || "";
		return s.remark || "";
	}
	function cellMeta(kind, s, col, extra = {}) {
		return {
			kind,
			student: s.student,
			component: col?.component || "",
			assessment_type: col?.assessment_type || "",
			orig: origOf(kind, s, col),
			numeric: ["mark", "deduction", "reexam", "improvement"].includes(kind),
			...extra,
		};
	}

	/** Save every edited cell of a tab ("sheet" | "reexam") in one request. */
	async function save(tab) {
		const cells = tab === "sheet" ? sheetCells : reexamCells;
		if (saving[tab] || !cells.dirty.value.length) return;
		if (cells.invalid.value.length) {
			status[tab] = { kind: "error", text: `${cells.invalid.value.length} value(s) are not valid — fix the red cells first.` };
			return;
		}
		const entries = cells.dirty.value;
		saving[tab] = true;
		status[tab] = { kind: "saving", text: `Saving ${entries.length} change(s)…` };
		try {
			const changes = entries.map(([, c]) => ({
				kind: c.kind,
				student: c.student,
				component: c.component,
				assessment_type: c.assessment_type,
				value: c.value,
			}));
			const r = await gradesApi.saveChanges(sel, changes);
			cells.applyResults(entries, r.results || []);
			applyRows(r.rows || {});
			const failed = (r.results || []).filter((x) => !x.ok).length;
			status[tab] = failed
				? { kind: "error", text: `${entries.length - failed} saved · ${failed} not saved — hover the red cells for the reason.` }
				: { kind: "ok", text: `All ${entries.length} change(s) saved.` };
			return failed === 0;
		} catch (e) {
			status[tab] = { kind: "error", text: e.message || "Couldn't save. Please try again." };
			throw e;
		} finally {
			saving[tab] = false;
		}
	}

	/** Fresh stored values of the saved students, into both tabs. */
	function applyRows(rows) {
		for (const [sid, row] of Object.entries(rows)) {
			const s = data.value?.students.find((x) => x.student === sid);
			if (s) Object.assign(s, pick(row, ["status", "total", "grade", "updated_final_marks", "updated_grade", "attendance_status", "remark", "arrear_marker", "improved", "entries"]));
			const r = reexam.value?.students.find((x) => x.student === sid);
			if (r)
				Object.assign(
					r,
					pick(row, ["previous_total", "previous_grade", "re_exam_grade", "improvement_marks", "improvement_grade", "updated_final_marks", "updated_grade", "arrear_marker", "improved", "entries"]),
				);
		}
	}

	return {
		sel, data, info, loading, error, canEdit, load, reset,
		reexam, reexamLoading, reexamError, loadReexam,
		sheetCells, reexamCells, sheetValue, cellMeta, save, saving, status,
		setStatus: (st, students) => gradesApi.setStatus(sel, st, students),
		autoGenerate: () => gradesApi.autoGenerate(sel),
	};
}

function pick(obj, keys) {
	const out = {};
	for (const k of keys) if (k in obj) out[k] = obj[k];
	return out;
}
