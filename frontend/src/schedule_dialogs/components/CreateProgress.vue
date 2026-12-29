<template>
	<!-- Progress of a create request (run.js), in place of the step's content.
	     Until the first update arrives the bar shows no number, so it never
	     looks stuck at 0%. -->
	<div class="flex min-h-full flex-col items-center justify-center gap-5 px-4 py-10 text-center" role="status" aria-live="polite">
		<span class="flex size-12 items-center justify-center rounded-full bg-surface-gray-2" aria-hidden="true">
			<Spinner size="lg" class="text-ink-gray-7" />
		</span>
		<div>
			<div class="text-base font-semibold text-ink-gray-9">{{ title }}…</div>
			<p v-if="subtitle" class="mt-0.5 text-p-sm text-ink-gray-6">{{ subtitle }}</p>
		</div>
		<div class="w-full max-w-md text-left">
			<Progress :value="state.percent" :label="state.total ? `${state.percent}%` : 'Starting'" :hint="state.total > 0">
				<template #hint>
					<span class="text-p-xs tabular-nums text-ink-gray-6">{{ state.done }} of {{ state.total }}</span>
				</template>
			</Progress>
			<div class="mt-2 flex flex-wrap justify-between gap-2 text-p-xs text-ink-gray-6">
				<span>Keep this window open until it finishes.</span>
				<span v-if="state.elapsed >= 3" class="tabular-nums">{{ elapsed }} elapsed</span>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Progress, Spinner } from "frappe-ui";

const props = defineProps({
	state: { type: Object, required: true }, // useCreateRun().state
	title: { type: String, required: true }, // "Creating 24 sessions"
	subtitle: { type: String, default: "" },
});

const elapsed = computed(() => `${Math.floor(props.state.elapsed / 60)}:${String(props.state.elapsed % 60).padStart(2, "0")}`);
</script>
