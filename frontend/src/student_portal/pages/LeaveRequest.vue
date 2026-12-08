<template>
	<div class="space-y-4">
		<PageHeader title="Leave Request" description="Apply for academic leave and track your requests" />
		<PageSkeleton v-if="page.loading && !data" :blocks="['kpi-4', 'form-4', 'list-4']" what="leave requests" />
		<LoadError v-else-if="page.error && !data" what="your leave requests" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<section class="grid grid-cols-2 gap-2.5 sm:gap-3.5 lg:grid-cols-4" aria-label="Leave summary">
				<KpiTile label="Total" icon="lucide-calendar" :value="data.counts.total" />
				<KpiTile label="Pending" icon="lucide-hourglass" :value="data.counts.Pending" />
				<KpiTile label="Approved" icon="lucide-calendar-check" :value="data.counts.Approved" />
				<KpiTile label="Rejected" icon="lucide-calendar-x" :value="data.counts.Rejected" :tone="data.counts.Rejected ? 'danger' : ''" />
			</section>

			<div v-if="submitted" class="sp-card flex items-start gap-2.5 border-sp-success px-4 py-3 text-sm text-ink-gray-8" role="status">
				<span class="lucide-circle-check mt-0.5 size-4 shrink-0 text-sp-success" aria-hidden="true" />
				<span>Leave request submitted. Reference: <strong>{{ submitted.name }}</strong> — {{ plural(submitted.days, "day") }}.</span>
			</div>

			<LeaveForm @submitted="onSubmitted" />
			<LeaveHistory :requests="data.requests" :counts="data.counts" />
		</template>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import KpiTile from "../components/common/KpiTile.vue";
import LeaveForm from "../components/leave/LeaveForm.vue";
import LeaveHistory from "../components/leave/LeaveHistory.vue";
import { academicsApi } from "../services/academics";
import { notify } from "../utils/notify";
import { plural } from "../utils/format";

const page = academicsApi.leaveRequests();
const data = computed(() => page.data);
const submitted = ref(null);

function onSubmitted(res) {
	submitted.value = res;
	notify.success(`Leave request ${res.name} submitted`);
	page.reload();
}
</script>
