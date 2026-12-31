<template>
	<!-- Date & Recurrence, Time Slots and Calendar Exclusions of a schedule
	     (schedule.js), one section per row under #lead (the class). Field
	     errors show once `showErrors` is set. -->
	<div class="flex min-w-0 flex-col gap-4">
		<slot name="lead" />
		<FormSection title="Date & recurrence">
			<div class="grid gap-3 sm:grid-cols-3">
				<DatePicker
					v-model="form.start_date"
					label="Start date"
					required
					:format="dateFormat"
					:min="min || undefined"
					:max="max || undefined"
					:clearable="false"
					placeholder="Pick a date"
					:description="startDescription"
					:error="err('start_date')"
					@change="schedule.setDefaultDay()"
				/>
				<!-- side/align put the menu in popper mode, whose layer sits above the dialog -->
				<Select v-model="form.repeat" label="Repeat" :options="REPEAT_OPTIONS" side="bottom" align="start" class="w-full" />
				<DatePicker
					v-if="schedule.repeats.value"
					v-model="form.repeats_till"
					label="Repeats till"
					required
					:format="dateFormat"
					:min="form.start_date || min || undefined"
					:max="max || undefined"
					placeholder="Pick a date"
					:description="tillDescription"
					:error="err('repeats_till')"
				/>
			</div>
		</FormSection>

		<FormSection title="Time slots" description="One or more time slots per day. The venue is optional.">
			<div v-if="schedule.isWeekly.value" class="flex flex-col gap-1.5">
				<FormLabel label="Weekdays" />
				<div class="flex flex-wrap gap-1.5" role="group" aria-label="Weekdays">
					<Button
						v-for="d in DAYS"
						:key="d.key"
						:label="d.short"
						size="sm"
						:variant="isOn(d.key) ? 'solid' : 'outline'"
						:disabled="isOff(d.key)"
						:aria-pressed="isOn(d.key)"
						:aria-label="d.key"
						:tooltip="isOff(d.key) ? 'Weekly off. Untick Holidays & weekly offs under Calendar exclusions to use it.' : undefined"
						class="min-w-12"
						@click="schedule.toggleDay(d.key)"
					/>
				</div>
			</div>

			<div
				v-if="!schedule.groups.value.length"
				class="rounded-4 border border-dashed border-outline-gray-2 px-4 py-5 text-center text-p-sm text-ink-gray-6"
			>
				Pick one or more weekdays to set the class times.
			</div>

			<div v-if="schedule.groups.value.length" class="grid gap-2 xl:grid-cols-2">
				<div v-for="group in schedule.groups.value" :key="group.day || 'all'" class="rounded-5 bg-surface-gray-1 px-3 py-2.5">
					<div class="mb-2 flex flex-wrap items-center justify-between gap-2">
						<span class="text-sm font-semibold text-ink-gray-8">{{ group.label }}</span>
						<div class="flex gap-1">
							<Button
								v-if="group.day && schedule.selectedDays.value.length > 1"
								label="Copy to all days"
								size="sm"
								variant="ghost"
								icon-left="lucide-copy"
								@click="copy(group.day)"
							/>
							<Button label="Add slot" size="sm" variant="ghost" icon-left="lucide-plus" @click="schedule.addSlot(group.day)" />
						</div>
					</div>
					<div class="flex flex-col gap-2">
						<div v-for="(slot, i) in group.slots" :key="i" class="flex flex-wrap items-center gap-2">
							<TimePicker
								:model-value="hhmm(slot.from_time)"
								format="hh:mm A"
								class="w-28"
								:aria-label="`${group.label} start time`"
								@update:model-value="(v) => (slot.from_time = hhmmss(v))"
							/>
							<span class="lucide-arrow-right size-4 text-ink-gray-4" aria-hidden="true" />
							<TimePicker
								:model-value="hhmm(slot.to_time)"
								format="hh:mm A"
								class="w-28"
								:min="hhmm(slot.from_time) || undefined"
								:aria-label="`${group.label} end time`"
								@update:model-value="(v) => (slot.to_time = hhmmss(v))"
							/>
							<span class="w-12 shrink-0 text-center text-p-xs tabular-nums text-ink-gray-6">
								{{ duration(slot.from_time, slot.to_time) || "–" }}
							</span>
							<div class="min-w-[10rem] flex-1">
								<VenuePicker
									v-model="slot.venue"
									:args="schedule.availabilityArgs(slot, group.day)"
									:aria-label="`${group.label} venue`"
								/>
							</div>
							<Button
								icon="lucide-x"
								size="sm"
								variant="ghost"
								:label="`Remove ${group.label} slot ${i + 1}`"
								:disabled="group.slots.length <= 1"
								@click="schedule.removeSlot(group.day, i)"
							/>
						</div>
					</div>
				</div>
			</div>

			<p v-if="copied" class="text-p-xs text-ink-gray-6" role="status">{{ copied }}</p>
			<Alert v-if="err('slots')" theme="red" :title="err('slots')" />
			<slot name="slots-note" />
		</FormSection>

		<FormSection title="Calendar exclusions" description="Dates left out of the schedule.">
			<div class="grid gap-3 sm:grid-cols-3">
				<Checkbox
					v-model="form.skip_holidays"
					label="Holidays & weekly offs"
					description="Institutional holidays and Sundays. Untick for make-up sessions."
				/>
				<Checkbox v-model="form.skip_exams" label="Exam periods" description="Exam periods in the Institutional Calendar." />
				<Checkbox
					v-model="form.skip_others"
					label="Events & other days"
					description="Orientation, events and other non-teaching days."
				/>
			</div>
		</FormSection>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { Alert, Button, Checkbox, DatePicker, FormLabel, Select, TimePicker } from "frappe-ui";
import { dateFormat as deskDateFormat } from "../desk.js";
import { duration } from "../format.js";
import { DAYS, REPEAT_OPTIONS } from "../schedule.js";
import FormSection from "./FormSection.vue";
import VenuePicker from "./VenuePicker.vue";

const props = defineProps({
	schedule: { type: Object, required: true }, // useSchedule()
	showErrors: { type: Boolean, default: false },
	min: { type: String, default: "" }, // first allowed date (term start)
	max: { type: String, default: "" }, // last allowed date (term end)
	startDescription: { type: String, default: "Date of the first session." },
	tillDescription: { type: String, default: "" },
});

const form = props.schedule.form;
const dateFormat = deskDateFormat();
const copied = ref("");
let copiedTimer = null;

const isOff = (day) => props.schedule.offDays.value.includes(day);
const isOn = (day) => !isOff(day) && props.schedule.selectedDays.value.includes(day);
const err = (field) => (props.showErrors ? props.schedule.errors.value[field] || "" : "");

const hhmm = (t) => (t ? t.slice(0, 5) : "");
const hhmmss = (t) => (!t ? "" : t.length === 5 ? `${t}:00` : t);

function copy(day) {
	props.schedule.copyToAll(day);
	copied.value = `Copied ${day}'s slots to every picked day.`;
	clearTimeout(copiedTimer);
	copiedTimer = setTimeout(() => (copied.value = ""), 3000);
}
</script>
