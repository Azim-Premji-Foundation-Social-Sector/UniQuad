<template>
	<!-- A dialog in steps: the title, the steps in a row, an optional #tabs
	     row, then the current step's heading and content and its #actions. -->
	<Dialog v-model:open="open" size="4xl" :dismissible="dismissible">
		<template #title>
			<div class="flex items-center gap-3">
				<span class="flex size-9 shrink-0 items-center justify-center rounded-full bg-surface-gray-2" aria-hidden="true">
					<span :class="[icon, 'size-4 text-ink-gray-7']" />
				</span>
				<div class="min-w-0">
					<h2 class="text-xl font-semibold text-ink-gray-9">{{ title }}</h2>
					<p v-if="subtitle" class="truncate text-p-sm text-ink-gray-6">{{ subtitle }}</p>
				</div>
			</div>
		</template>

		<div class="-mt-2 flex flex-col gap-4">
			<StepBar v-model="step" :steps="steps" />
			<slot name="tabs" />
			<div>
				<h3 class="text-base font-semibold text-ink-gray-9">{{ heading }}</h3>
				<p v-if="description" class="mt-0.5 text-p-sm text-ink-gray-6">{{ description }}</p>
			</div>
			<div class="-mx-1 max-h-[calc(100vh-25rem)] min-h-[12rem] overflow-y-auto px-1 pb-1">
				<slot />
			</div>
		</div>

		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<slot name="actions" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Dialog } from "frappe-ui";
import StepBar from "./StepBar.vue";

defineProps({
	title: { type: String, required: true },
	subtitle: { type: String, default: "" },
	icon: { type: String, required: true },
	steps: { type: Array, required: true }, // [{ value, label, done, disabled }]
	heading: { type: String, required: true }, // of the current step
	description: { type: String, default: "" },
	dismissible: { type: Boolean, default: true }, // false while a run is in progress
});
const open = defineModel("open", { type: Boolean, required: true });
const step = defineModel("step", { type: String, required: true });
</script>
