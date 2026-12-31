<template>
	<!-- Add or change one interview slot: date, time, seats, Zoom details, waiting room -->
	<FormDialog
		v-model:open="open"
		:title="slot?.name ? 'Change interview slot' : 'Add an interview slot'"
		:message="slot?.assigned ? `${slot.assigned} candidate(s) are already in this slot: if they were mailed, its date, time and link cannot change (reschedule them instead).` : ''"
		:fields="fields"
		confirm-label="Save slot"
		theme="gray"
		:submit="save"
	/>
</template>

<script setup>
import { toast } from "frappe-ui";
import { computed } from "vue";
import FormDialog from "../common/FormDialog.vue";
import { officeApi } from "../../services/office";

const props = defineProps({
	round: { type: String, required: true },
	slot: { type: Object, default: null }, // an interview_slots row, or null for a new slot
	maxPerSlot: { type: Number, default: 8 },
});
const emit = defineEmits(["saved"]);
const open = defineModel("open", { type: Boolean, default: false });
const hhmm = (t) => (t || "").slice(0, 5);

const fields = computed(() => {
	const s = props.slot || {};
	return [
		{ name: "slot_date", label: "Date", type: "date", required: true, default: s.slot_date || "" },
		{ name: "from_time", label: "From", type: "time", required: true, default: hhmm(s.from_time) },
		{ name: "to_time", label: "To", type: "time", required: true, default: hhmm(s.to_time) },
		{ name: "capacity", label: `Seats (at most ${props.maxPerSlot})`, type: "number", required: true, default: String(s.capacity || props.maxPerSlot) },
		{ name: "meeting_link", label: "Zoom meeting link (https://…)", required: true, default: s.meeting_link || "" },
		{ name: "meeting_id", label: "Meeting ID", default: s.meeting_id || "" },
		{ name: "passcode", label: "Passcode", default: s.passcode || "" },
		{ name: "waiting_room", label: "The Waiting Room is switched on for this meeting in Zoom", type: "checkbox", default: !!s.waiting_room || !props.slot },
	];
});

async function save(v) {
	const n = Number(v.capacity);
	if (!Number.isInteger(n) || n < 1 || n > props.maxPerSlot) throw new Error(`Seats must be 1 to ${props.maxPerSlot}.`);
	if (!/^https:\/\/\S+$/.test(String(v.meeting_link).trim())) throw new Error("The meeting link must be the full https:// link from Zoom.");
	if (hhmm(v.to_time) <= hhmm(v.from_time)) throw new Error("'To' must be after 'From'.");
	await officeApi.saveSlot(props.round, {
		...(props.slot?.name ? { name: props.slot.name } : {}),
		slot_date: v.slot_date,
		from_time: `${hhmm(v.from_time)}:00`,
		to_time: `${hhmm(v.to_time)}:00`,
		capacity: n,
		meeting_link: String(v.meeting_link).trim(),
		meeting_id: String(v.meeting_id || "").trim(),
		passcode: String(v.passcode || "").trim(),
		waiting_room: v.waiting_room ? 1 : 0,
	}); // a refusal from the server stays in the dialog
	toast.success(props.slot?.name ? "Slot changed." : "Slot added.");
	open.value = false;
	emit("saved");
}
</script>
