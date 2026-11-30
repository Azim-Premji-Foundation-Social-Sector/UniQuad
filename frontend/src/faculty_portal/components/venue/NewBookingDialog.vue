<template>
	<!-- New venue request. Venues listed are the ones of the chosen type, big enough, allowed for the
	     faculty member's roles and free for the chosen time (Venue Booking get_venue_query); the
	     server checks overlaps and past times again on submit. Times are the institution's local time. -->
	<Dialog :open="open" title="New venue booking" size="2xl" @update:open="$emit('update:open', $event)">
		<form id="fp-new-booking" class="space-y-5" novalidate @submit.prevent="submit">
			<p class="text-p-sm text-ink-gray-6">Provide the details below to request a venue.</p>
			<div class="grid gap-4 sm:grid-cols-2">
				<FormControl v-model="form.venue_type" type="select" label="Venue type" required :options="typeOptions" :error="errors.venue_type" />
				<FormControl v-model="form.attendees" type="number" label="Expected attendees" required :min="1" :error="errors.attendees" />
				<FormControl v-model="form.start" type="datetime-local" label="Start date & time" required :min="minStart" :error="errors.start" />
				<FormControl v-model="form.end" type="datetime-local" label="End date & time" required :min="form.start || minStart" :error="errors.end" />
			</div>
			<div>
				<FormControl
					v-model="form.room"
					type="select"
					label="Room / venue"
					required
					:options="roomOptions"
					:disabled="!rooms.list.length"
					:error="errors.room"
				/>
				<p class="mt-1.5 flex items-center gap-1.5 text-xs" :class="roomHint.tone" aria-live="polite">
					<span :class="[roomHint.icon, 'size-3.5']" aria-hidden="true" />{{ roomHint.text }}
				</p>
			</div>
			<FormControl v-model="form.event_name" label="Event / purpose" required placeholder="e.g. Guest lecture, seminar, meeting" :error="errors.event_name" />
			<div>
				<FormControl v-model="form.reason" type="textarea" label="Description / remarks" :maxlength="500" :rows="3" />
				<p class="mt-1 text-right text-xs text-ink-gray-5">{{ form.reason.length }}/500</p>
			</div>
			<ErrorMessage :message="serverError" />
		</form>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="$emit('update:open', false)" />
				<Button variant="solid" class="fp-btn-brand" type="submit" form="fp-new-booking" icon-left="lucide-send" label="Submit booking" :loading="saving" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Dialog, ErrorMessage, FormControl, toast } from "frappe-ui";
import { useVenueTypes } from "../../composables/usePortalData";
import { facultyPortalApi } from "../../services/facultyPortal";
import { errorMessage } from "../../utils/notify";

const props = defineProps({ open: { type: Boolean, default: false } });
const emit = defineEmits(["update:open", "created"]);

const types = useVenueTypes();
const typeOptions = computed(() => [{ label: "Select a venue type", value: "" }, ...(types.data || []).map((t) => ({ label: t, value: t }))]);

// datetime-local works in the device's clock: "YYYY-MM-DDTHH:MM"
const pad = (n) => String(n).padStart(2, "0");
const local = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
const plusMinutes = (value, m) => local(new Date(new Date(value).getTime() + m * 60000));
// The next half hour (a start of "now" was already in the past on submit)
function nextSlot() {
	const d = new Date();
	d.setSeconds(0, 0);
	d.setMinutes(d.getMinutes() < 30 ? 30 : 60);
	return local(d);
}
const minStart = ref(local(new Date()));

const blank = () => {
	const start = nextSlot();
	return { venue_type: "", attendees: 1, start, end: plusMinutes(start, 60), room: "", event_name: "", reason: "" };
};
const form = reactive(blank());
const errors = reactive({});
const serverError = ref("");
const saving = ref(false);

watch(
	() => props.open,
	(isOpen) => {
		if (!isOpen) return;
		Object.assign(form, blank());
		for (const k of Object.keys(errors)) delete errors[k];
		serverError.value = "";
		minStart.value = local(new Date());
	},
);

// Moving the start keeps the chosen length; an end before the start is pushed after it
watch(
	() => form.start,
	(start, old) => {
		if (!start) return;
		const length = old && form.end ? new Date(form.end) - new Date(old) : 3600000;
		form.end = plusMinutes(start, Math.max(30, Math.round(length / 60000)));
	},
);

// Free venues for the chosen type / size / time, refreshed as they change (latest reply wins)
const rooms = reactive({ list: [], loading: false, error: "" });
let seq = 0;
let timer = null;
watch(
	() => [form.venue_type, form.attendees, form.start, form.end, props.open],
	() => {
		clearTimeout(timer);
		timer = setTimeout(loadRooms, 300);
	},
);
const sqlTime = (v) => (v ? v.replace("T", " ") + ":00" : "");
async function loadRooms() {
	const mine = ++seq;
	if (!props.open || !form.venue_type || !(Number(form.attendees) > 0)) {
		Object.assign(rooms, { list: [], loading: false, error: "" });
		form.room = "";
		return;
	}
	rooms.loading = true;
	const filters = { venue_type: form.venue_type, expected_attendees: Number(form.attendees), include_booked: 0, sort_order: "asc" };
	if (form.start && form.end && form.start < form.end) {
		filters.start_datetime = sqlTime(form.start);
		filters.end_datetime = sqlTime(form.end);
	}
	try {
		const list = await facultyPortalApi.venueOptions(filters);
		if (mine !== seq) return;
		Object.assign(rooms, { list: (list || []).filter((r) => !r.is_booked), error: "" });
		if (!rooms.list.some((r) => r.value === form.room)) form.room = "";
	} catch (err) {
		if (mine === seq) Object.assign(rooms, { list: [], error: errorMessage(err, "Couldn't load venues.") });
	} finally {
		if (mine === seq) rooms.loading = false;
	}
}
const roomOptions = computed(() => [
	{ label: rooms.list.length ? "Select a venue" : "Select venue type and attendees first", value: "" },
	...rooms.list.map((r) => ({ label: `${r.description || r.value} — capacity ${r.capacity}`, value: r.value })),
]);
const roomHint = computed(() => {
	if (rooms.loading) return { icon: "lucide-loader-circle animate-spin", text: "Checking availability…", tone: "text-ink-gray-5" };
	if (rooms.error) return { icon: "lucide-circle-alert", text: rooms.error, tone: "text-fp-danger" };
	if (!form.venue_type) return { icon: "lucide-info", text: "Choose a venue type to see the free venues.", tone: "text-ink-gray-5" };
	if (!rooms.list.length) return { icon: "lucide-circle-x", text: "No venue of this type is free for that time and size. Try another time or type.", tone: "text-fp-danger" };
	if (form.room) return { icon: "lucide-circle-check", text: "Venue is available for booking.", tone: "text-fp-success" };
	return { icon: "lucide-info", text: `${rooms.list.length} venue${rooms.list.length === 1 ? "" : "s"} free for that time.`, tone: "text-ink-gray-5" };
});

function validate() {
	for (const k of Object.keys(errors)) delete errors[k];
	if (!form.venue_type) errors.venue_type = "Please select a venue type.";
	if (!(Number(form.attendees) >= 1)) errors.attendees = "Enter a valid number of attendees.";
	if (!form.start) errors.start = "Start date & time is required.";
	else if (new Date(form.start) < new Date()) errors.start = "The start can't be in the past.";
	if (!form.end || (form.start && form.end <= form.start)) errors.end = "End time must be after the start time.";
	if (!form.room) errors.room = "Please select a room / venue.";
	if (!form.event_name.trim()) errors.event_name = "Event / purpose is required.";
	return !Object.keys(errors).length;
}

async function submit() {
	serverError.value = "";
	if (!validate()) return;
	saving.value = true;
	try {
		await facultyPortalApi.createVenueBooking({
			event_name: form.event_name.trim(),
			venue_type: form.venue_type,
			room: form.room,
			start_datetime: sqlTime(form.start),
			end_datetime: sqlTime(form.end),
			expected_attendees: Number(form.attendees),
			reason: form.reason.trim(),
		});
		toast.success("Venue booking request submitted");
		emit("update:open", false);
		emit("created");
	} catch (err) {
		serverError.value = errorMessage(err, "Couldn't submit the booking. Please try again.");
	} finally {
		saving.value = false;
	}
}
</script>
