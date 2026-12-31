<template>
	<!-- Progress of a batch run (batchRunner.js) while it runs, then its outcome. -->
	<div class="flex flex-col gap-3" aria-live="polite">
		<div v-if="state.running" class="rounded-lg border border-outline-gray-2 p-4">
			<Progress :value="percent" :label="runningLabel" hint>
				<template #hint>
					<span class="text-p-sm tabular-nums text-ink-gray-6">{{ state.done }} of {{ state.total }}</span>
				</template>
			</Progress>
			<div class="mt-3 flex flex-wrap items-center justify-between gap-2 text-p-sm text-ink-gray-6">
				<span class="tabular-nums">
					{{ counts.ok }} {{ doneLabel.toLowerCase() }}<template v-if="counts.failed"> · {{ counts.failed }} failed</template>
				</span>
				<Button
					:label="state.stopping ? 'Stopping…' : 'Stop'"
					:disabled="state.stopping"
					size="sm"
					variant="outline"
					icon-left="lucide-circle-stop"
					@click="emit('stop')"
				/>
			</div>
			<p class="mt-2 text-p-xs text-ink-gray-5">Keep this window open until it finishes. Stop ends it after the sessions in progress.</p>
		</div>

		<template v-else-if="state.total">
			<Alert v-if="state.error" theme="red" title="The run did not finish" :description="`${state.error} Sessions not reached are unchanged.`" />
			<Alert
				v-else-if="state.stopped"
				theme="amber"
				title="Stopped"
				:description="`${counts.ok} ${doneLabel.toLowerCase()}, ${counts.failed} failed, ${counts.skipped} not done.`"
			/>
			<Alert
				v-else-if="counts.failed"
				theme="amber"
				:title="`${counts.ok} ${doneLabel.toLowerCase()}, ${counts.failed} failed`"
				description="The failed sessions are unchanged. Their reasons are listed below."
			/>
			<Alert v-else theme="green" :title="`${counts.ok} ${counts.ok === 1 ? 'session' : 'sessions'} ${doneLabel.toLowerCase()}`" />
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Alert, Button, Progress } from "frappe-ui";
import { tally } from "../batchRunner.js";

const props = defineProps({
	state: { type: Object, required: true }, // useBatchRunner().state
	names: { type: Array, required: true }, // the sessions sent
	runningLabel: { type: String, required: true }, // "Deleting sessions"
	doneLabel: { type: String, required: true }, // "Deleted"
});
const emit = defineEmits(["stop"]);

const percent = computed(() => (props.state.total ? Math.round((props.state.done / props.state.total) * 100) : 0));
const counts = computed(() => tally(props.state, props.names));
</script>
