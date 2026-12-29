<template>
	<!-- The steps of a stepped dialog, in a row: a bar over each step, green
	     for done steps and dark for the current one, then its icon and label.
	     Steps the user cannot go to yet are disabled. -->
	<nav aria-label="Steps">
		<ol class="flex gap-1">
			<li v-for="(step, i) in steps" :key="step.value" class="min-w-0 flex-1">
				<button
					type="button"
					class="group flex w-full min-w-0 flex-col gap-2 rounded-1 pb-1 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 disabled:cursor-not-allowed"
					:disabled="step.disabled"
					:aria-current="isCurrent(step) ? 'step' : undefined"
					@click="model = step.value"
				>
					<span
						class="h-0.5 w-full rounded-full transition-colors"
						:class="step.done ? 'bg-surface-green-7' : isCurrent(step) ? 'bg-surface-gray-7' : 'bg-surface-gray-3'"
						aria-hidden="true"
					/>
					<span class="flex min-w-0 items-center gap-1.5 text-p-sm" :class="labelClass(step)">
						<span
							v-if="step.done"
							class="lucide-circle-check size-4 shrink-0 text-ink-green-7"
							aria-hidden="true"
						/>
						<span
							v-else
							class="flex size-4 shrink-0 items-center justify-center rounded-full border text-[10px] font-semibold leading-none tabular-nums"
							:class="isCurrent(step) ? 'border-ink-gray-9' : 'border-current'"
							aria-hidden="true"
						>{{ i + 1 }}</span>
						<span class="truncate">{{ step.label }}</span>
						<span v-if="step.done" class="sr-only">(done)</span>
					</span>
				</button>
			</li>
		</ol>
	</nav>
</template>

<script setup>
defineProps({
	steps: { type: Array, required: true }, // [{ value, label, done, disabled }]
});
const model = defineModel({ type: String, required: true });

const isCurrent = (step) => step.value === model.value;

function labelClass(step) {
	if (step.done) return `${isCurrent(step) ? "font-semibold" : "font-medium"} text-ink-green-7`;
	if (isCurrent(step)) return "font-semibold text-ink-gray-9";
	return step.disabled ? "text-ink-gray-4" : "text-ink-gray-5 group-enabled:group-hover:text-ink-gray-7";
}
</script>
