// Assessment Marks view: the scheduled assessments of a course and the 1st / 2nd submission marks
// sheet of one of them. Edits are kept per student and saved in one save_marks request (full row
// values of the changed students); rows the server refuses stay changed with the reason.
import { computed, reactive, ref } from "vue";
import { assessmentApi } from "../services/grades";
import { fmtMark, markError } from "./useGradeCells";

const FIELDS = ["first", "second", "remarks"];

export function useAssessmentMarks() {
	const list = ref(null); // { course_name, term, assessments }
	const listLoading = ref(false);
	const listError = ref(null);
	const sheet = ref(null); // { info, students }
	const sheetLoading = ref(false);
	const sheetError = ref(null);
	const current = ref("");
	const edits = reactive({}); // student -> { first, second, remarks }
	const rowErrors = reactive({}); // student -> server message
	const saving = ref(false);
	const status = ref(null);

	let seq = 0;
	async function loadList(c) {
		const mine = ++seq;
		list.value = null;
		listError.value = null;
		listLoading.value = true;
		try {
			const d = await assessmentApi.list(c);
			if (mine === seq) list.value = d;
		} catch (e) {
			if (mine === seq) listError.value = e;
		} finally {
			if (mine === seq) listLoading.value = false;
		}
	}

	let sheetSeq = 0;
	async function openSheet(c, item) {
		const mine = ++sheetSeq;
		current.value = item;
		clearEdits();
		status.value = null;
		sheetError.value = null;
		sheetLoading.value = true;
		try {
			const d = await assessmentApi.sheet(c, item);
			if (mine === sheetSeq) sheet.value = d;
		} catch (e) {
			if (mine === sheetSeq) {
				sheet.value = null;
				sheetError.value = e;
			}
		} finally {
			if (mine === sheetSeq) sheetLoading.value = false;
		}
	}

	function closeSheet() {
		sheetSeq++;
		current.value = "";
		sheet.value = null;
		clearEdits();
	}

	function clearEdits() {
		for (const k of Object.keys(edits)) delete edits[k];
		for (const k of Object.keys(rowErrors)) delete rowErrors[k];
	}

	const orig = (s, f) => (f === "remarks" ? s.remarks || "" : fmtMark(s[f]));
	const value = (s, f) => (edits[s.student] && f in edits[s.student] ? edits[s.student][f] : orig(s, f));

	function set(s, f, v) {
		const row = (edits[s.student] ||= {});
		row[f] = String(v ?? "");
		if (FIELDS.every((k) => !(k in row) || row[k] === orig(s, k))) delete edits[s.student];
		delete rowErrors[s.student];
	}

	const max = computed(() => sheet.value?.info?.max_marks || null);
	const fieldError = (s, f) => (f === "remarks" ? "" : markError(value(s, f), max.value, f === "first" ? "1st submission" : "2nd submission"));
	const dirtyStudents = computed(() => (sheet.value?.students || []).filter((s) => edits[s.student]));
	const invalidCount = computed(() => dirtyStudents.value.filter((s) => fieldError(s, "first") || fieldError(s, "second")).length);

	async function save(c) {
		if (saving.value || !dirtyStudents.value.length) return;
		if (invalidCount.value) {
			status.value = { kind: "error", text: `${invalidCount.value} row(s) have marks that are not valid — fix the red cells first.` };
			return;
		}
		const rows = dirtyStudents.value.map((s) => ({
			student: s.student,
			first: value(s, "first"),
			second: sheet.value.info.has_second ? value(s, "second") : "",
			remarks: value(s, "remarks"),
		}));
		saving.value = true;
		status.value = { kind: "saving", text: `Saving ${rows.length} student(s)…` };
		try {
			const r = await assessmentApi.save(c, current.value, rows);
			const failed = Object.fromEntries((r.errors || []).map((e) => [e.student, e.error]));
			const kept = {};
			for (const row of rows) if (failed[row.student]) kept[row.student] = { ...edits[row.student] };
			const fresh = await assessmentApi.sheet(c, current.value);
			sheet.value = fresh;
			clearEdits();
			Object.assign(edits, kept);
			Object.assign(rowErrors, failed);
			const n = (r.saved || []).length;
			const k = Object.keys(failed).length;
			status.value = k
				? { kind: "error", text: `${n} saved, ${k} not saved — see the highlighted rows.` }
				: { kind: "ok", text: `${n} saved.` };
			return k === 0;
		} catch (e) {
			status.value = { kind: "error", text: e.message || "Couldn't save. Please try again." };
			throw e;
		} finally {
			saving.value = false;
		}
	}

	return {
		list, listLoading, listError, loadList,
		sheet, sheetLoading, sheetError, current, openSheet, closeSheet,
		edits, rowErrors, value, set, fieldError, dirtyStudents, saving, status, save, clearEdits,
	};
}
