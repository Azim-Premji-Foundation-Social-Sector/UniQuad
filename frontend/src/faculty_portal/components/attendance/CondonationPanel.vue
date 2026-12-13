<template>
	<!-- Pending attendance condonation requests of my classes: Recommend / Not recommend. -->
	<div>
		<div v-if="list.loading && !list.data" class="space-y-2"><Skeleton v-for="i in 3" :key="i" class="h-20 w-full rounded-5" /></div>
		<LoadError v-else-if="list.error" compact what="condonation requests" :error="list.error" :loading="list.loading" @retry="list.reload()" />
		<EmptyState v-else-if="!rows.length" compact ok icon="lucide-circle-check" title="No pending condonation requests" description="Requests from students of your classes will appear here." />
		<ul v-else class="space-y-2.5">
			<li v-for="r in rows" :key="r.name" class="fp-radius-sm border border-fp-border p-3.5">
				<div class="flex flex-wrap items-start justify-between gap-2">
					<div class="min-w-0">
						<p class="text-sm-semibold text-ink-gray-9">{{ r.student_name }} <span class="font-mono text-xs font-normal text-ink-gray-5">{{ r.student }}</span></p>
						<p class="text-xs text-ink-gray-6">{{ r.course_name }}</p>
					</div>
					<StatusBadge :status="r.recommendation" :tone="TONE[r.recommendation] || 'warning'" />
				</div>
				<dl class="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-xs sm:grid-cols-4">
					<div><dt class="text-ink-gray-5">Sessions</dt><dd class="font-semibold text-ink-gray-8">{{ r.sessions }} ({{ r.hours }} h)</dd></div>
					<div><dt class="text-ink-gray-5">Absence</dt><dd class="font-semibold text-ink-gray-8">{{ r.from_date || "—" }}<template v-if="r.to_date && r.to_date !== r.from_date"> – {{ r.to_date }}</template></dd></div>
					<div><dt class="text-ink-gray-5">Reason</dt><dd class="font-semibold text-ink-gray-8">{{ r.reason || "—" }}</dd></div>
					<div><dt class="text-ink-gray-5">Submitted</dt><dd class="font-semibold text-ink-gray-8">{{ r.submitted_on }}</dd></div>
				</dl>
				<p v-if="r.remarks" class="mt-2 text-xs text-ink-gray-6">Your remarks: {{ r.remarks }}</p>
				<div v-if="!session.isPreview" class="mt-3 flex flex-wrap gap-2">
					<Button size="sm" variant="solid" class="fp-btn-brand" icon-left="lucide-thumbs-up" label="Recommend" @click="ask(r, 'Recommended')" />
					<Button size="sm" icon-left="lucide-thumbs-down" label="Not recommend" @click="ask(r, 'Not Recommended')" />
				</div>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button, Skeleton, dialog } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import StatusBadge from "../common/StatusBadge.vue";
import { attendanceApi } from "../../services/attendance";
import { loadNotifications } from "../../composables/useNotifications";
import { session } from "../../stores/session";
import { notify } from "../../utils/notify";

const props = defineProps({
	// useCall of get_condonation_requests
	list: { type: Object, required: true },
});
const emit = defineEmits(["changed"]);
const TONE = { Recommended: "success", "Not Recommended": "danger", Pending: "warning" };
const rows = computed(() => props.list.data || []);

function ask(r, recommendation) {
	dialog.prompt({
		title: recommendation === "Recommended" ? "Recommend condonation?" : "Not recommend condonation?",
		message: `${r.student_name} · ${r.course_name}`,
		fields: [{ name: "remarks", label: "Remarks (optional)", type: "textarea", defaultValue: r.remarks }],
		confirmLabel: recommendation === "Recommended" ? "Recommend" : "Not recommend",
		onConfirm: async ({ values }) => {
			await attendanceApi.recommend(r.name, recommendation, values.remarks || "");
			notify.success("Recommendation saved");
			props.list.reload();
			loadNotifications();
			emit("changed");
		},
	});
}
</script>
