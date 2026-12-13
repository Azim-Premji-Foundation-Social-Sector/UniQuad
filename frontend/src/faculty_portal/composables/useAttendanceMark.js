// The "Student Attendance Tool" dialog: one session's roster (Present / Absent), its Class or OH
// Participants (participated + mark 0–10), the lock / upcoming read-only rules, and Save.
// Same behaviour as the old portal: a status other than Absent shows as Present; an OH session's
// attendance follows its participants list (participated → Present).
import { computed, reactive } from "vue";
import { attendanceApi } from "../services/attendance";
import { session as portal } from "../stores/session";

export function useAttendanceMark() {
	const state = reactive({
		open: false,
		row: null, // the session row from the page data
		tab: "att", // att | cp
		loading: false,
		error: null,
		roster: [], // [{ student, student_name, reg_id, student_image, present, attendance_record, … }]
		baseline: {}, // { student: present } as loaded
		audit: null,
		lock: null,
		canMark: true,
		cp: { loading: false, loaded: false, error: null, ctx: null, students: [], baseline: "", recorded: false },
		search: "",
		saving: false,
		saveError: "",
	});

	const isOH = computed(() => state.row?.category === "oh");
	const marking = computed(() => !!portal.settings.enable_attendance_marking && state.canMark);
	const readOnlyReason = computed(() => {
		const r = state.row;
		if (!r) return "";
		if (r.not_held) return "not_held";
		if (state.lock?.locked || r.locked) return "locked";
		if (r.computed_status === "Upcoming") return "upcoming";
		if (!marking.value) return "disabled";
		if (portal.isPreview) return "preview";
		return "";
	});
	const readOnly = computed(() => !!readOnlyReason.value);

	const counts = computed(() => {
		const present = state.roster.filter((s) => s.present).length;
		return { total: state.roster.length, present, absent: state.roster.length - present };
	});
	const cpSnapshot = () => JSON.stringify(state.cp.students.map((s) => [s.student, s.participated, s.grade]));
	const attDirty = computed(() => state.roster.some((s) => s.present !== state.baseline[s.student]));
	const cpDirty = computed(() => state.cp.loaded && cpSnapshot() !== state.cp.baseline);
	const dirty = computed(() => !readOnly.value && (attDirty.value || cpDirty.value));
	const cpAvailable = computed(() => !!state.cp.ctx?.available);
	// OH sessions are marked on their participants list when there is one
	const ohUsesParticipants = computed(() => isOH.value && cpAvailable.value);

	async function openSession(row, { tab = "att" } = {}) {
		Object.assign(state, {
			open: true, row, tab: row.category === "oh" ? "cp" : tab, error: null, search: "", saveError: "",
			roster: [], baseline: {}, audit: null, lock: null,
		});
		state.cp = { loading: false, loaded: false, error: null, ctx: null, students: [], baseline: "", recorded: false };
		await loadRoster();
		if (state.tab === "cp" || row.category === "oh" || row.has_cp) await loadParticipation();
	}

	async function loadRoster() {
		const name = state.row.name;
		state.loading = true;
		state.error = null;
		try {
			const d = await attendanceApi.roster(name);
			if (state.row?.name !== name) return;
			// Anything but Absent shows as Present, so an unmarked session starts all Present (as before)
			state.roster = d.students.map((s) => ({ ...s, present: s.status !== "Absent" }));
			state.baseline = Object.fromEntries(state.roster.map((s) => [s.student, s.present]));
			state.audit = d.session_audit;
			state.lock = d.lock;
			state.canMark = d.can_mark !== false;
		} catch (err) {
			state.error = err;
		} finally {
			state.loading = false;
		}
	}

	async function loadParticipation() {
		const name = state.row.name;
		state.cp.loading = true;
		state.cp.error = null;
		try {
			const d = await attendanceApi.participation(name);
			if (state.row?.name !== name) return;
			const present = Object.fromEntries(state.roster.map((s) => [s.student, s.present]));
			state.cp.ctx = d.context;
			state.cp.recorded = !!d.slot_recorded;
			state.cp.students = (d.students || []).map((s) => ({
				...s,
				// Never recorded: everyone Present is ticked as participating (as before)
				participated: d.slot_recorded ? !!s.participated : present[s.student] !== false,
				grade: s.grade === null || s.grade === undefined ? "" : String(s.grade),
			}));
			// The default ticks count as a change only once the faculty member edits something
			state.cp.baseline = cpSnapshot();
			state.cp.loaded = true;
		} catch (err) {
			state.cp.error = err;
		} finally {
			state.cp.loading = false;
		}
		if (isOH.value && !cpAvailable.value) state.tab = "att";
	}

	function rosterStatus(student) {
		const r = state.roster.find((s) => s.student === student);
		return r ? (r.present ? "Present" : "Absent") : "";
	}

	function gradeError(s) {
		if (!s.participated || s.grade === "" || s.grade === null) return "";
		const n = Number(s.grade);
		const max = state.cp.ctx?.max_grade || 10;
		if (!Number.isFinite(n) || n < 0 || n > max) return `Enter a mark from 0 to ${max}`;
		return "";
	}

	function setAll(value) {
		if (readOnly.value) return;
		if (state.tab === "cp") {
			for (const s of state.cp.students) {
				if (!value) {
					s.participated = false;
					s.grade = "";
				} else if (isOH.value || rosterStatus(s.student) === "Present") s.participated = true;
			}
		} else state.roster.forEach((s) => (s.present = value));
	}

	function buildPayload() {
		let attendance = state.roster.map((s) => ({ student: s.student, status: s.present ? "Present" : "Absent" }));
		let participation = null;
		// Sent when edited, for OH always, and when a never-recorded hour is saved from its own tab
		const cpOnScreen = state.tab === "cp" && !state.cp.recorded;
		if (state.cp.loaded && cpAvailable.value && (cpDirty.value || ohUsesParticipants.value || cpOnScreen)) {
			participation = state.cp.students.map((s) => ({
				student: s.student,
				participated: s.participated ? 1 : 0,
				grade: s.participated && s.grade !== "" ? Number(s.grade) : null,
			}));
		}
		// OH: whoever attended the office hour is Present
		if (ohUsesParticipants.value) {
			const attended = new Set(state.cp.students.filter((s) => s.participated).map((s) => s.student));
			attendance = state.roster.map((s) => ({ student: s.student, status: attended.has(s.student) ? "Present" : "Absent" }));
		}
		return { attendance, participation };
	}

	async function save() {
		state.saveError = "";
		if (state.cp.students.some((s) => gradeError(s))) {
			state.tab = "cp";
			state.saveError = "Some marks are not valid. Fix the highlighted marks first.";
			return null;
		}
		const { attendance, participation } = buildPayload();
		state.saving = true;
		try {
			return await attendanceApi.save(state.row.name, attendance, participation);
		} finally {
			state.saving = false;
		}
	}

	function close() {
		state.open = false;
	}

	return {
		state, isOH, readOnly, readOnlyReason, counts, dirty, cpAvailable, ohUsesParticipants, marking,
		openSession, loadParticipation, rosterStatus, gradeError, setAll, save, close,
	};
}
