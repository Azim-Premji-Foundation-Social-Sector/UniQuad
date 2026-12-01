<template>
	<!-- RFID window of a session: Activate (once) → a countdown while it is open → Closed. -->
	<Button
		v-if="!activated"
		size="sm"
		variant="solid"
		class="fp-btn-brand"
		icon-left="lucide-radio-tower"
		label="Activate RFID Attendance"
		:loading="busy"
		@click="activate"
	/>
	<span v-else-if="left > 0" class="inline-flex items-center gap-1.5 rounded-full bg-fp-success-soft px-3 py-1 text-xs-semibold text-fp-success" role="timer" aria-live="off">
		<span class="lucide-radio-tower size-3.5 animate-pulse" aria-hidden="true" />RFID active · {{ mmss }}
	</span>
	<span v-else class="inline-flex items-center gap-1.5 rounded-full bg-surface-gray-2 px-3 py-1 text-xs-semibold text-ink-gray-6">
		<span class="lucide-wifi-off size-3.5" aria-hidden="true" />RFID closed
	</span>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Button } from "frappe-ui";
import { attendanceApi } from "../../services/attendance";
import { notify } from "../../utils/notify";

const props = defineProps({
	session: { type: Object, required: true }, // row with name, rfid_activated, rfid_seconds_left
});
const emit = defineEmits(["activated"]);

const activated = ref(false);
const left = ref(0);
const busy = ref(false);
let timer = null;

function start(seconds) {
	clearInterval(timer);
	// Seconds left come from the server, so the device clock / time zone doesn't matter
	const ends = Date.now() + seconds * 1000;
	left.value = seconds;
	timer = seconds > 0 ? setInterval(() => {
		left.value = Math.max(0, Math.round((ends - Date.now()) / 1000));
		if (!left.value) clearInterval(timer);
	}, 1000) : null;
}

watch(
	() => props.session.name,
	() => {
		activated.value = !!props.session.rfid_activated;
		start(props.session.rfid_seconds_left || 0);
	},
	{ immediate: true },
);
onBeforeUnmount(() => clearInterval(timer));

const mmss = computed(() => `${Math.floor(left.value / 60)}:${String(left.value % 60).padStart(2, "0")}`);

async function activate() {
	busy.value = true;
	try {
		const r = await attendanceApi.activateRfid(props.session.name);
		activated.value = true;
		start(r.rfid_seconds_left || 0);
		emit("activated", r.rfid_seconds_left || 0);
	} catch (err) {
		notify.error(err, "Couldn't activate RFID attendance.");
	} finally {
		busy.value = false;
	}
}
</script>
