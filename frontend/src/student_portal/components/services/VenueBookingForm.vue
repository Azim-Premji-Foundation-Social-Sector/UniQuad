<template>
	<!-- New Venue Booking (state and rules in composables/useVenueBookingForm.js) -->
	<SectionCard title="New Venue Booking" icon="lucide-circle-plus">
		<form class="space-y-4" novalidate @submit.prevent="onSubmit">
			<p class="flex items-start gap-2 text-p-sm text-ink-gray-6">
				<span class="lucide-info mt-0.5 size-4 shrink-0 text-sp-info" aria-hidden="true" />
				All bookings are reviewed by the administration. Select the venue type and attendees first to load available rooms.
			</p>
			<!-- Venue Types are limited by role (Venue Type > Allowed Roles); none may be open to this student -->
			<p v-if="!venueTypes.length" class="flex items-start gap-2 rounded-4 bg-sp-warning-soft px-3 py-2 text-p-sm text-sp-warning" role="status">
				<span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true" />
				No venue types are open for you to book. Please contact the administration office.
			</p>
			<div class="grid gap-4 sm:grid-cols-2">
				<FormControl
					v-model="f.form.venue_type"
					type="select"
					label="Venue Type"
					required
					:options="typeOptions"
					:disabled="!venueTypes.length"
					:error="f.errors.venue_type"
				/>
				<FormControl
					v-model="f.form.attendees"
					type="number"
					inputmode="numeric"
					label="Expected Attendees"
					placeholder="How many people?"
					required
					:min="1"
					:error="f.errors.attendees"
				/>
				<FormControl v-model="f.form.start" type="datetime-local" label="Start Date & Time" required :min="f.minStart.value" :error="f.errors.start" />
				<FormControl v-model="f.form.end" type="datetime-local" label="End Date & Time" required :min="f.form.start || f.minStart.value" :error="f.errors.end" />
			</div>
			<p v-if="f.duration.value" class="inline-flex items-center gap-1.5 rounded-full bg-sp-accent-soft px-3 py-1 text-xs font-medium text-sp-accent">
				<span class="lucide-clock size-3.5" aria-hidden="true" />Duration: {{ f.duration.value }}
			</p>
			<div>
				<FormControl
					v-model="f.form.room"
					type="select"
					label="Venue / Room"
					required
					:options="f.roomOptions.value"
					:disabled="!f.rooms.list.length"
					:error="f.errors.room"
				/>
				<p class="mt-1.5 flex items-center gap-1.5 text-xs" :class="f.roomHint.value.tone" aria-live="polite">
					<span :class="[f.roomHint.value.icon, 'size-3.5 shrink-0']" aria-hidden="true" />{{ f.roomHint.value.text }}
				</p>
			</div>
			<FormControl v-model="f.form.event_name" label="Event / Purpose" required :maxlength="140" placeholder="e.g. Study Group, Moot Practice, Club Meeting" :error="f.errors.event_name" />
			<div>
				<FormControl v-model="f.form.reason" type="textarea" label="Description" :rows="3" :maxlength="500" placeholder="Any special requirements (optional)" :error="f.errors.reason" />
				<p class="mt-1 text-right text-xs text-ink-gray-5">{{ f.form.reason.length }}/500</p>
			</div>

			<div>
				<span class="mb-1.5 block text-xs text-ink-gray-5">Attachment <span class="text-ink-gray-4">(optional)</span></span>
				<label
					class="flex min-h-[72px] cursor-pointer flex-col items-center justify-center gap-1 sp-radius-sm border border-dashed border-outline-gray-3 px-4 py-3 text-center"
					:class="f.errors.file ? 'border-sp-danger' : ''"
				>
					<input ref="fileInput" type="file" class="sr-only" :accept="ATTACHMENT_ACCEPT" @change="onFile" />
					<span class="lucide-cloud-upload size-6 text-sp-accent" aria-hidden="true" />
					<span class="break-all text-sm text-ink-gray-7">{{ f.form.file ? f.form.file.name : "Tap to attach a file" }}</span>
					<span class="text-xs text-ink-gray-5">PDF, Image, DOC · max {{ ATTACHMENT_MAX_MB }} MB</span>
				</label>
				<p v-if="f.errors.file" class="mt-1 text-xs text-ink-red-7">{{ f.errors.file }}</p>
				<Button v-if="f.form.file" class="mt-1.5" size="sm" variant="ghost" icon-left="lucide-x" label="Remove file" @click="clearFile" />
			</div>

			<ErrorMessage :message="f.serverError.value" />
			<div class="flex flex-wrap justify-end gap-2">
				<Button icon-left="lucide-rotate-ccw" label="Clear Form" :disabled="!!f.saving.value" @click="clearAll" />
				<Button
					type="submit"
					variant="solid"
					class="sp-btn-brand"
					icon-left="lucide-send"
					:label="f.saving.value || 'Submit Booking'"
					:loading="!!f.saving.value"
				/>
			</div>
		</form>
	</SectionCard>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import { useVenueBookingForm } from "../../composables/useVenueBookingForm";
import { ATTACHMENT_ACCEPT, ATTACHMENT_MAX_MB } from "../../utils/services";

const props = defineProps({
	venueTypes: { type: Array, default: () => [] }, // ["Classroom", …] (Venue Type records)
});
const emit = defineEmits(["created"]);

const f = useVenueBookingForm({ onCreated: (name) => emit("created", name) });
const typeOptions = computed(() => [{ label: "Select Type", value: "" }, ...props.venueTypes.map((t) => ({ label: t, value: t }))]);

const fileInput = ref(null);
function onFile(e) {
	if (!f.setFile(e.target.files?.[0] || null)) e.target.value = "";
}
function clearFile() {
	f.setFile(null);
	if (fileInput.value) fileInput.value.value = "";
}
function clearAll() {
	f.reset();
	if (fileInput.value) fileInput.value.value = "";
}
async function onSubmit() {
	const name = await f.submit();
	if (name !== null && fileInput.value) fileInput.value.value = "";
}
</script>
