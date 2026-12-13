<template>
	<!-- Raise an appeal: pick a published result, the appeal type, give a reason -->
	<form class="space-y-5" novalidate @submit.prevent="submit">
		<fieldset>
			<legend class="mb-2 text-sm-semibold text-ink-gray-8">Result to appeal <span class="text-sp-danger">*</span></legend>
			<div class="grid max-h-[360px] gap-2 overflow-y-auto overscroll-contain pr-1">
				<label
					v-for="r in eligible"
					:key="r.key"
					class="flex min-h-[44px] cursor-pointer items-start gap-3 rounded-5 border p-3"
					:class="[result === r.key ? 'border-[var(--sp-accent)] bg-sp-accent-soft' : 'border-sp-border', r.all_blocked ? 'cursor-not-allowed opacity-60' : '']"
				>
					<input v-model="result" type="radio" name="ga-result" class="mt-1" :value="r.key" :disabled="r.all_blocked" />
					<span class="min-w-0 flex-1">
						<span class="flex items-start justify-between gap-2">
							<span class="min-w-0">
								<span class="block text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ r.course_code }}</span>
								<span class="block font-semibold text-ink-gray-9">{{ r.course_name }}</span>
							</span>
							<GradeChip :grade="r.grade" :sr-label="true" />
						</span>
						<span class="mt-1 block text-xs text-ink-gray-6">{{ r.exam_name }}<template v-if="r.marks != null"> · {{ r.marks }} marks</template></span>
						<span v-if="r.active_types.length" class="mt-1 flex items-center gap-1 text-xs text-sp-warning">
							<span class="lucide-hourglass size-3.5" aria-hidden="true" />{{ r.all_blocked ? "All appeal types in progress" : `Open: ${r.active_types.join(", ")}` }}
						</span>
					</span>
				</label>
			</div>
		</fieldset>

		<fieldset>
			<legend class="mb-2 text-sm-semibold text-ink-gray-8">Appeal type <span class="text-sp-danger">*</span></legend>
			<div class="grid gap-2">
				<label
					v-for="t in types"
					:key="t.value"
					class="flex min-h-[44px] cursor-pointer items-start gap-2.5 rounded-5 border p-3"
					:class="[type === t.value ? 'border-[var(--sp-accent)] bg-sp-accent-soft' : 'border-sp-border', taken.includes(t.value) ? 'cursor-not-allowed opacity-60' : '']"
				>
					<input v-model="type" type="radio" name="ga-type" class="mt-1" :value="t.value" :disabled="taken.includes(t.value)" />
					<span>
						<span class="flex items-center gap-1.5 font-semibold text-ink-gray-9"><span :class="[t.icon, 'size-4 text-sp-accent']" aria-hidden="true" />{{ t.value }}</span>
						<span class="mt-0.5 block text-xs text-ink-gray-6">{{ t.hint }}</span>
						<span v-if="taken.includes(t.value)" class="mt-0.5 block text-xs font-semibold text-sp-warning">Already open for this course</span>
					</span>
				</label>
			</div>
		</fieldset>

		<div>
			<Textarea
				v-model="reason"
				label="Reason for appeal"
				required
				:rows="5"
				:maxlength="maxReason"
				placeholder="Explain clearly why you believe the grade or marks need correction — e.g. which question, what was expected, and why."
				:aria-invalid="short ? 'true' : undefined"
			/>
			<div class="mt-1 flex justify-between text-xs">
				<span class="text-ink-gray-5">Minimum {{ minReason }} characters</span>
				<span :class="short ? 'font-semibold text-sp-danger' : 'text-ink-gray-5'" aria-live="polite">{{ reason.length }} / {{ maxReason }}</span>
			</div>
		</div>

		<Textarea v-model="remarks" label="Supporting remarks (optional)" :rows="3" :maxlength="maxRemarks" placeholder="Any additional context or references" />

		<ErrorMessage :message="error" />
		<div class="flex justify-end">
			<Button type="submit" variant="solid" class="sp-btn-brand w-full sm:w-auto" size="md" icon-left="lucide-send" label="Submit appeal" :loading="submitting" />
		</div>
	</form>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, ErrorMessage, Textarea } from "frappe-ui";
import GradeChip from "../common/GradeChip.vue";

const props = defineProps({
	// [{ key, exam_plan, exam_name, course, course_name, course_code, grade, marks, active_types, all_blocked }]
	eligible: { type: Array, default: () => [] },
	// [{ value, icon, hint }]
	types: { type: Array, default: () => [] },
	minReason: { type: Number, default: 20 },
	maxReason: { type: Number, default: 2000 },
	maxRemarks: { type: Number, default: 1000 },
	submitting: { type: Boolean, default: false },
});
const emit = defineEmits(["submit"]);

const result = ref("");
const type = ref(props.types[0]?.value || "");
const reason = ref("");
const remarks = ref("");
const error = ref("");

const chosen = computed(() => props.eligible.find((r) => r.key === result.value) || null);
const taken = computed(() => chosen.value?.active_types || []);
const short = computed(() => {
	const n = reason.value.trim().length;
	return n > 0 && n < props.minReason;
});

// Types already open for the chosen course can't be picked: move to the first free one
watch([result, type], () => {
	error.value = "";
	if (taken.value.includes(type.value)) type.value = props.types.find((t) => !taken.value.includes(t.value))?.value || "";
});

function submit() {
	error.value = "";
	if (!chosen.value) return (error.value = "Please choose the result you want to appeal.");
	if (!type.value) return (error.value = "Please choose an appeal type.");
	if (reason.value.trim().length < props.minReason) return (error.value = `Please describe your reason in at least ${props.minReason} characters.`);
	emit("submit", {
		examPlan: chosen.value.exam_plan,
		course: chosen.value.course,
		appealType: type.value,
		reason: reason.value.trim(),
		remarks: remarks.value.trim(),
	});
}

function reset() {
	result.value = "";
	reason.value = "";
	remarks.value = "";
}
defineExpose({ reset, setError: (msg) => (error.value = msg) });
</script>
