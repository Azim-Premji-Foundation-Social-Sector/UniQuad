<template>
	<!-- One student's attendance record over time (who changed it, and how) -->
	<Dialog :open="!!student" size="lg" :title="`Attendance History`" @update:open="(v) => !v && $emit('close')">
		<p class="-mt-2 mb-3 text-p-sm text-ink-gray-6">{{ student?.student_name }} · {{ student?.reg_id }}</p>
		<div v-if="loading" class="space-y-2"><Skeleton v-for="i in 3" :key="i" class="h-8 w-full rounded-3" /></div>
		<ErrorMessage v-else-if="error" :message="errorMessage(error)" />
		<template v-else>
			<div class="fp-scroll-x">
				<table class="w-full min-w-[420px] text-left text-sm">
					<thead>
						<tr class="border-b border-fp-border text-xs uppercase tracking-wide text-ink-gray-5">
							<th class="py-2 pr-3 font-semibold">Date</th>
							<th class="py-2 pr-3 font-semibold">Status</th>
							<th class="py-2 pr-3 font-semibold">By</th>
							<th class="py-2 font-semibold">Type</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="(e, i) in entries" :key="i" class="border-b border-fp-border last:border-0">
							<td class="whitespace-nowrap py-2 pr-3 text-ink-gray-7">{{ e.date }}</td>
							<td class="py-2 pr-3"><StatusBadge :status="e.status" /></td>
							<td class="py-2 pr-3 text-ink-gray-8">{{ e.by }}</td>
							<td class="py-2 text-ink-gray-7">{{ e.type_label }}</td>
						</tr>
					</tbody>
				</table>
			</div>
			<p v-if="!tracked" class="mt-3 flex gap-1.5 text-xs text-ink-gray-5">
				<span class="lucide-info mt-0.5 size-3.5 shrink-0" aria-hidden="true" />Earlier changes were not tracked; this is the current record.
			</p>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from "vue";
import { Dialog, ErrorMessage, Skeleton } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import { attendanceApi } from "../../services/attendance";
import { errorMessage } from "../../utils/notify";

const props = defineProps({ student: { type: Object, default: null } });
defineEmits(["close"]);

const loading = ref(false);
const error = ref(null);
const entries = ref([]);
const tracked = ref(true);

watch(
	() => props.student?.attendance_record,
	async (record) => {
		if (!record) return;
		loading.value = true;
		error.value = null;
		try {
			const d = await attendanceApi.history(record);
			entries.value = d.entries;
			tracked.value = d.tracked;
		} catch (err) {
			error.value = err;
		} finally {
			loading.value = false;
		}
	},
);
</script>
