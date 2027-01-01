<template>
	<!-- /clat-office/change-requests: candidates' requests to change a locked portal field (given by
	     the Consortium). Approve: the field opens for the candidate. Reject: it stays locked, with a reason.
	     Who decides: CLAT Settings → Rules → "Who approves" (and admins); the server checks it. -->
	<div>
		<PageHeader title="Change requests" subtitle="Candidates asking to change a field from their CLAT record (gender, mobile numbers)" />
		<UnderlineTabs v-model="status" :options="tabs" class="mb-4" />

		<ErrorMessage v-if="list.error" :message="list.error" />
		<div v-else-if="!list.data" class="space-y-2"><Skeleton v-for="i in 3" :key="i" class="h-20 w-full" /></div>
		<template v-else>
			<div v-if="!list.data.rows.length" class="rounded-xl border border-dashed border-outline-gray-2 bg-surface-base px-4 py-12 text-center">
				<span class="lucide-inbox mx-auto mb-2 block size-8 text-ink-gray-4" aria-hidden="true" />
				<p class="text-p-sm text-ink-gray-5">{{ status === "Pending" ? "No requests waiting for a decision." : "No requests here." }}</p>
			</div>
			<ul v-else class="space-y-3">
				<li v-for="r in list.data.rows" :key="r.name" class="rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
					<div class="flex flex-wrap items-start justify-between gap-3">
						<div class="min-w-0 space-y-1">
							<p class="text-base-semibold text-ink-gray-9">
								<RouterLink :to="{ name: 'candidate', params: { name: r.candidate } }" class="text-clat-accent hover:underline">{{ r.candidate_name || r.candidate }}</RouterLink>
								<span class="text-ink-gray-5"> · {{ r.admit_card_number }}</span>
							</p>
							<p class="text-sm text-ink-gray-6">
								<span class="font-medium text-ink-gray-8">{{ r.label }}</span>
								<template v-if="r.current_value"> · now “{{ r.current_value }}”</template>
								· {{ r.admission_round }} · asked {{ fmtDT(r.requested_on) }}
							</p>
							<p class="whitespace-pre-line text-p-sm text-ink-gray-8">{{ r.reason }}</p>
							<p v-if="r.status !== 'Pending'" class="text-sm text-ink-gray-5">
								{{ r.status }} by {{ r.decided_by }} · {{ fmtDT(r.decided_on) }}<template v-if="r.decision_note"> · “{{ r.decision_note }}”</template>
							</p>
						</div>
						<div class="flex shrink-0 items-center gap-2">
							<Badge v-if="r.status !== 'Pending'" :theme="r.status === 'Approved' ? 'green' : 'red'" :label="r.status" />
							<template v-else>
								<Button theme="red" variant="subtle" icon-left="lucide-x" label="Reject" @click="ask(r, 'Rejected')" />
								<Button variant="solid" theme="green" icon-left="lucide-check" label="Approve" @click="ask(r, 'Approved')" />
							</template>
						</div>
					</div>
				</li>
			</ul>
		</template>

		<FormDialog
			v-model:open="dialogOpen"
			:title="decision === 'Approved' ? 'Approve the change?' : 'Reject the request?'"
			:message="dialogMessage"
			:fields="[{ name: 'note', label: decision === 'Approved' ? 'Note to the candidate (optional)' : 'Reason (shown to the candidate)', type: 'textarea', rows: 3, required: decision === 'Rejected' }]"
			:confirm-label="decision === 'Approved' ? 'Approve' : 'Reject'"
			:theme="decision === 'Approved' ? 'green' : 'red'"
			:submit="decide"
		/>
	</div>
</template>

<script setup>
import { Badge, Button, ErrorMessage, Skeleton, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import FormDialog from "../components/common/FormDialog.vue";
import UnderlineTabs from "../components/common/UnderlineTabs.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import { useAsync } from "../composables/useAsync";
import { officeApi } from "../services/office";
import { fmtDT } from "../../shared/clat/format";

const status = ref("Pending");
const list = useAsync(() => officeApi.fieldChangeRequests(status.value), { cacheKey: () => `changes:${status.value}` });
watch(status, () => list.reload());

const tabs = computed(() => [
	{ value: "Pending", label: "Waiting", count: list.data?.pending || 0 },
	{ value: "Approved", label: "Approved" },
	{ value: "Rejected", label: "Rejected" },
	{ value: "All", label: "All" },
]);

const dialogOpen = ref(false);
const current = ref(null);
const decision = ref("Approved");
const dialogMessage = computed(() => {
	const r = current.value;
	if (!r) return "";
	return decision.value === "Approved"
		? `${r.label} opens on ${r.candidate_name}'s application form, so they can change it.`
		: `${r.label} stays as it is for ${r.candidate_name}. They see your reason on the portal.`;
});

function ask(row, d) {
	current.value = row;
	decision.value = d;
	dialogOpen.value = true;
}

async function decide({ note }) {
	await officeApi.decideFieldChange(current.value.name, decision.value, note);
	toast.success(decision.value === "Approved" ? "Approved: the field is open for the candidate" : "Rejected");
	await list.reload();
}
</script>
