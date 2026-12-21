<template>
	<!-- Round → Verifiers: interview verifiers and document verifiers, each with their workload and who
	     still needs one (verifiers.get_verifier_board). The teams are set on the round, above this panel. -->
	<div class="space-y-4">
		<ErrorMessage v-if="board.error" :message="board.error" />
		<Skeleton v-if="!board.data" class="h-32 w-full" />
		<template v-else>
			<SectionCard v-for="k in kinds" :key="k.key" :icon="k.icon" :title="`${board.data.programme} ${k.title}`" :description="k.description">
				<template #header-right>
					<Button
						v-if="board.data.can_assign"
						variant="solid"
						:icon-left="k.icon"
						:label="`Auto-assign ${k.waiting.length} waiting`"
						:disabled="!k.waiting.length"
						@click="autoAssign(k)"
					/>
				</template>
				<div class="overflow-x-auto">
					<table class="w-full min-w-[520px] text-sm">
						<thead class="text-left text-xs text-ink-gray-5">
							<tr class="border-b border-outline-gray-1">
								<th class="py-2 font-normal">Verifier</th>
								<th class="px-2 py-2 text-right font-normal">Assigned</th>
								<th class="px-2 py-2 text-right font-normal">Still to verify</th>
								<th class="px-2 py-2 text-right font-normal">Verified</th>
							</tr>
						</thead>
						<tbody class="divide-y divide-outline-gray-1">
							<tr v-for="v in k.verifiers" :key="v.user">
								<td class="py-2 text-ink-gray-9">{{ v.label }}</td>
								<td class="px-2 py-2 text-right tabular-nums">{{ v.assigned }}</td>
								<td class="px-2 py-2 text-right tabular-nums" :class="v.to_verify ? 'text-ink-amber-4' : ''">{{ v.to_verify }}</td>
								<td class="px-2 py-2 text-right tabular-nums">{{ v.verified }}</td>
							</tr>
						</tbody>
					</table>
					<p v-if="!k.verifiers.length" class="py-6 text-center text-p-sm text-ink-gray-4">
						No {{ k.title }} yet.
						Add them above under <b>Teams for this round</b>, then Save.
					</p>
				</div>
				<div class="mt-4 rounded-5 bg-surface-gray-1 p-3">
					<div class="text-sm-medium text-ink-gray-8">Waiting for {{ k.one }} ({{ k.waiting.length }})</div>
					<ul v-if="k.waiting.length" class="mt-2 grid gap-1 sm:grid-cols-2">
						<li v-for="c in k.waiting" :key="c.name" class="text-p-sm">
							<RouterLink :to="{ name: 'candidate', params: { name: c.name }, query: { tab: 'verification' } }" class="hover:underline">{{ c.candidate_name }}</RouterLink>
							<span class="text-ink-gray-5"> · rank {{ c.clat_rank || "—" }} · {{ c.status }}</span>
						</li>
					</ul>
					<p v-else class="mt-1 text-p-sm text-ink-gray-5">Everyone who submitted the form has {{ k.one }}.</p>
				</div>
			</SectionCard>
		</template>
	</div>
</template>

<script setup>
import { Button, dialog, ErrorMessage, Skeleton, toast } from "frappe-ui";
import { computed } from "vue";
import SectionCard from "../common/SectionCard.vue";
import { useAsync } from "../../composables/useAsync";
import { recordsApi } from "../../services/records";

const props = defineProps({ round: { type: String, required: true } });
const emit = defineEmits(["changed"]);
const board = useAsync(() => recordsApi.verifierBoard(props.round));

const kinds = computed(() => [
	{
		key: "interview",
		icon: "lucide-video",
		title: "interview verifiers",
		one: "an interview verifier",
		description: "Take the online verification interview. A candidate can have several (the first is the lead). Verifiers with only the CLAT Document Verifier role see just their own candidates.",
		verifiers: board.data?.verifiers || [],
		waiting: board.data?.waiting || [],
	},
	{
		key: "document",
		icon: "lucide-file-check",
		title: "document verifiers",
		one: "a document verifier",
		description: "Check the uploaded documents (Verified / Not verified). One per candidate: set it on the candidate's Verification tab, or auto-assign here.",
		verifiers: board.data?.document_verifiers || [],
		waiting: board.data?.document_waiting || [],
	},
]);

function autoAssign(k) {
	dialog.confirm({
		title: `Assign ${k.title}`,
		message: `Give each waiting candidate ${k.one} from the team, in rank order (the one with the least still to verify first)? Each verifier is notified.`,
		confirmLabel: "Assign",
		onConfirm: async () => {
			const res = await recordsApi.autoAssignVerifiers(props.round, k.key);
			toast.success(`Assigned ${res?.assigned || 0}`);
			board.reload();
			emit("changed");
		},
	});
}
</script>
