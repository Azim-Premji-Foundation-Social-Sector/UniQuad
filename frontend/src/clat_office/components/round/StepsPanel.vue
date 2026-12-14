<template>
	<!-- The round's work list: how many candidates wait at each step, and the round-wide button -->
	<SectionCard title="Steps" icon="lucide-list-ordered" description="Who is waiting at each step of this round. Steps with a button run for everyone at that step.">
		<ol class="divide-y divide-outline-gray-1">
			<li v-for="(s, i) in steps" :key="s.key" class="flex flex-wrap items-center gap-3 py-3">
				<span class="flex size-7 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-sm-semibold text-ink-gray-6">{{ i + 1 }}</span>
				<div class="min-w-0 flex-1">
					<div class="text-base-medium text-ink-gray-9">{{ s.title }}</div>
					<div class="text-p-sm text-ink-gray-5">{{ s.hint }}</div>
				</div>
				<RouterLink :to="listRoute(s)" class="min-w-10 text-right text-xl-semibold tabular-nums hover:underline" :class="s.count ? 'text-ink-gray-9' : 'text-ink-gray-4'">{{ s.count }}</RouterLink>
				<Button v-if="s.button && canWrite && s.key !== 'assign_slots'" :label="s.button" :disabled="!s.count" @click="confirm(s)" />
				<Button v-else-if="s.key === 'assign_slots'" label="Interview slots ↓" variant="ghost" @click="$emit('slots')" />
			</li>
		</ol>
	</SectionCard>
</template>

<script setup>
import { Button, dialog } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import { notify } from "../../../shared/clat/notify";
import { officeApi } from "../../services/office";

const props = defineProps({
	round: { type: String, required: true },
	steps: { type: Array, required: true }, // get_summary().steps: { key, title, hint, count, filters, button }
	canWrite: { type: Boolean, default: false },
});
const emit = defineEmits(["changed", "slots"]);

// a step's filters are { admission_round, status: "X" | ["in", [...]], ... }: open the list on the status
function listRoute(s) {
	const st = s.filters.status;
	const status = Array.isArray(st) ? st[1].join(",") : st;
	return { name: "candidates", query: { round: props.round, status } };
}

function confirm(s) {
	dialog.confirm({
		title: `${s.button}?`,
		message: `This runs for the ${s.count} candidate${s.count === 1 ? "" : "s"} at "${s.title}" and sends their mails. More than 20 run in the background.`,
		confirmLabel: s.button,
		onConfirm: async () => {
			const r = await officeApi.runStageAction(props.round, s.key);
			if (r.queued) notify.info(`Started in the background for ${r.count} candidates.`);
			else if (r.message) notify.info(r.message);
			else notify.success(`${r.done} done${r.failed?.length ? `, ${r.failed.length} not changed` : ""}.`);
			emit("changed");
		},
	});
}
</script>
