// The schedule both dialogs build: Start Date, repeat, Repeats Till, the
// Calendar Exclusions, and one or more time slots per weekday (or for every
// session when the repeat is not weekly), each with an optional venue. The
// server reads it with slot_schedule.parse_schedule.

import { computed, reactive, ref } from "vue";
import { dayjs } from "frappe-ui";
import { minutes, plural } from "./format.js";

export const DAYS = [
	{ key: "Monday", short: "Mon" },
	{ key: "Tuesday", short: "Tue" },
	{ key: "Wednesday", short: "Wed" },
	{ key: "Thursday", short: "Thu" },
	{ key: "Friday", short: "Fri" },
	{ key: "Saturday", short: "Sat" },
	{ key: "Sunday", short: "Sun" },
];
export const REPEAT_OPTIONS = [
	{ label: "Weekly", value: "Weekly" },
	{ label: "Daily", value: "Daily" },
	{ label: "Monthly", value: "Monthly" },
	{ label: "Never (one session)", value: "Never" },
];
const WEEKLY_OFF = ["Sunday"]; // institutional weekly off
const DEFAULT_SLOT = { from_time: "09:00:00", to_time: "10:00:00", venue: "" };
/** Longest repeat the server accepts, in days. */
const MAX_REPEAT_DAYS = 366;

export function useSchedule(startDate) {
	const form = reactive({
		start_date: startDate,
		repeat: "Weekly",
		repeats_till: "",
		skip_holidays: true,
		skip_exams: true,
		skip_others: false,
	});
	const days = reactive({}); // weekday -> { selected, slots }
	const commonSlots = ref([{ ...DEFAULT_SLOT }]);

	const isWeekly = computed(() => form.repeat === "Weekly");
	const repeats = computed(() => form.repeat !== "Never");
	const offDays = computed(() => (form.skip_holidays ? WEEKLY_OFF : []));
	const selectedDays = computed(() =>
		DAYS.filter((d) => !offDays.value.includes(d.key) && days[d.key]?.selected).map((d) => d.key),
	);

	function getDay(day) {
		if (!days[day]) {
			// A new day starts with the times of a day already picked
			const template = selectedDays.value.map((d) => days[d].slots)[0] || [DEFAULT_SLOT];
			days[day] = { selected: false, slots: template.map((s) => ({ ...s })) };
		}
		return days[day];
	}

	/** The slot groups shown: one per picked weekday, or one for every session. */
	const groups = computed(() =>
		isWeekly.value
			? selectedDays.value.map((day) => ({ day, label: day, slots: days[day].slots }))
			: [{ day: null, label: "Session time", slots: commonSlots.value }],
	);

	const slotsFor = (day) => (day ? getDay(day).slots : commonSlots.value);

	function toggleDay(day) {
		const d = getDay(day);
		d.selected = !d.selected;
	}

	function addSlot(day) {
		const slots = slotsFor(day);
		slots.push(nextSlot(slots[slots.length - 1]));
	}

	function removeSlot(day, index) {
		const slots = slotsFor(day);
		if (slots.length > 1) slots.splice(index, 1);
	}

	function copyToAll(source) {
		const slots = getDay(source).slots;
		selectedDays.value.forEach((day) => {
			if (day !== source) days[day].slots = slots.map((s) => ({ ...s }));
		});
	}

	/** Pick the Start Date's weekday while no day is picked yet. */
	function setDefaultDay() {
		if (!form.start_date || Object.values(days).some((d) => d.selected)) return;
		const day = dayjs(form.start_date).format("dddd");
		if (!offDays.value.includes(day)) getDay(day).selected = true;
	}

	/** Every slot to send, with its weekday (null when not weekly). */
	const slots = computed(() =>
		isWeekly.value
			? selectedDays.value.flatMap((day) => days[day].slots.map((s) => ({ ...s, day })))
			: commonSlots.value.map((s) => ({ ...s, day: null })),
	);

	const venues = computed(() => [...new Set(slots.value.map((s) => s.venue).filter(Boolean))]);

	/** "2 days a week · 3 slots" */
	const summary = computed(() => {
		const count = plural(slots.value.length, "slot");
		if (!isWeekly.value) return form.repeat === "Never" ? `One session · ${count}` : `${form.repeat} · ${count}`;
		return `${plural(selectedDays.value.length, "day")} a week · ${count}`;
	});

	/** Field problems, keyed by field ("start_date", "repeats_till", "slots"). */
	const errors = computed(() => {
		const out = {};
		if (!form.start_date) out.start_date = "Select the Start Date.";
		if (repeats.value) {
			if (!form.repeats_till) out.repeats_till = "Select the Repeats Till date.";
			else if (form.start_date && form.repeats_till < form.start_date) out.repeats_till = "Repeats Till cannot be before the Start Date.";
			else if (form.start_date && dayjs(form.repeats_till).diff(form.start_date, "day") > MAX_REPEAT_DAYS) {
				out.repeats_till = "A schedule can run for at most one year.";
			}
		}
		const slotError = checkSlots(slots.value, isWeekly.value);
		if (slotError) out.slots = slotError;
		return out;
	});

	/** The schedule in the shape parse_schedule reads. */
	function payload() {
		return {
			start_date: form.start_date,
			repeat: form.repeat,
			repeats_till: repeats.value ? form.repeats_till : null,
			slots: slots.value,
			skip_holidays: form.skip_holidays ? 1 : 0,
			skip_exams: form.skip_exams ? 1 : 0,
			skip_others: form.skip_others ? 1 : 0,
		};
	}

	/** Venue availability args for one slot, or null until its dates and
	 * times are complete (the server would refuse them). */
	function availabilityArgs(slot, day) {
		if (!form.start_date || !slot.from_time || !slot.to_time || slot.to_time <= slot.from_time) return null;
		if (repeats.value) {
			const span = form.repeats_till ? dayjs(form.repeats_till).diff(form.start_date, "day") : -1;
			if (span < 0 || span > MAX_REPEAT_DAYS) return null;
		}
		return {
			schedule: {
				start_date: form.start_date,
				repeat: form.repeat,
				repeats_till: repeats.value ? form.repeats_till : null,
				skip_holidays: form.skip_holidays ? 1 : 0,
				slots: [{ day, from_time: slot.from_time, to_time: slot.to_time }],
			},
		};
	}

	return {
		form,
		isWeekly,
		repeats,
		offDays,
		selectedDays,
		groups,
		slots,
		venues,
		summary,
		errors,
		toggleDay,
		addSlot,
		removeSlot,
		copyToAll,
		setDefaultDay,
		payload,
		availabilityArgs,
	};
}

function checkSlots(slots, weekly) {
	if (weekly && !slots.length) return "Pick at least one weekday.";
	for (const s of slots) {
		const where = s.day || "the session";
		if (!s.from_time || !s.to_time) return `Set the start and end time for ${where}.`;
		if (s.to_time <= s.from_time) return `The end time must be after the start time for ${where}.`;
	}
	const clash = slots.find((a, i) => slots.some((b, j) => j > i && a.day === b.day && a.from_time < b.to_time && b.from_time < a.to_time));
	if (clash) return `Two time slots on ${clash.day || "the same day"} overlap.`;
	return "";
}

/** The slot after `last`: as long, starting when it ends, in the same venue. */
function nextSlot(last) {
	if (!last?.from_time || !last?.to_time) return { ...DEFAULT_SLOT };
	const length = minutes(last.to_time) - minutes(last.from_time);
	const from = minutes(last.to_time);
	const to = from + length;
	if (length <= 0 || to > 24 * 60 - 1) return { ...DEFAULT_SLOT };
	return { from_time: hhmmss(from), to_time: hhmmss(to), venue: last.venue || "" };
}

function hhmmss(total) {
	return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}:00`;
}
