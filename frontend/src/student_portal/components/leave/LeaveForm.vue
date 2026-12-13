<template>
	<!-- Apply for leave: from / to dates, live day count, reason -->
	<SectionCard title="Apply for leave" icon="lucide-circle-plus">
		<form class="space-y-4" novalidate @submit.prevent="submit">
			<div class="flex items-start gap-2.5 rounded-5 bg-sp-info-soft px-3 py-2.5 text-sm text-ink-gray-8">
				<span class="lucide-info mt-0.5 size-4 shrink-0 text-sp-info" aria-hidden="true" />
				Leave requests are reviewed by the Registrar's Office. Please apply at least 2 working days in advance.
			</div>
			<div class="grid gap-3 sm:grid-cols-2">
				<FormControl v-model="form.fromDate" type="date" label="From Date" required />
				<FormControl v-model="form.toDate" type="date" label="To Date" :min="form.fromDate || undefined" required />
			</div>
			<div v-if="days > 0">
				<StatusBadge status="Pending" :label="`${plural(days, 'day')} requested`" tone="warning" size="md" />
			</div>
			<FormControl
				v-model="form.reason"
				type="textarea"
				label="Reason"
				:rows="4"
				:maxlength="2000"
				placeholder="Briefly explain the reason for your leave request…"
				required
			/>
			<ErrorMessage :message="error" />
			<div class="flex flex-wrap justify-end gap-2">
				<Button type="button" size="md" label="Clear" :disabled="saving" @click="clear" />
				<Button type="submit" variant="solid" class="sp-btn-brand" size="md" icon-left="lucide-send" label="Submit Request" :loading="saving" />
			</div>
		</form>
	</SectionCard>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import { academicsApi } from "../../services/academics";
import { errorMessage } from "../../utils/notify";
import { plural } from "../../utils/format";

const emit = defineEmits(["submitted"]);

const form = reactive({ fromDate: "", toDate: "", reason: "" });
const saving = ref(false);
const error = ref("");

// Calendar days, both ends included (as the server counts them)
const days = computed(() => {
	if (!form.fromDate || !form.toDate) return 0;
	const diff = Math.round((Date.parse(form.toDate) - Date.parse(form.fromDate)) / 86400000) + 1;
	return diff > 0 ? diff : 0;
});

function clear() {
	form.fromDate = "";
	form.toDate = "";
	form.reason = "";
	error.value = "";
}

async function submit() {
	error.value = "";
	if (!form.fromDate) return (error.value = "Please select From Date.");
	if (!form.toDate) return (error.value = "Please select To Date.");
	if (!form.reason.trim()) return (error.value = "Please provide a reason.");
	if (form.toDate < form.fromDate) return (error.value = "To Date must be on or after From Date.");
	saving.value = true;
	try {
		const res = await academicsApi.submitLeaveRequest({ ...form, reason: form.reason.trim() });
		clear();
		emit("submitted", res);
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		saving.value = false;
	}
}
</script>
