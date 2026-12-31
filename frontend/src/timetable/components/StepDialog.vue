<template>
	<!-- A dialog in steps: the title, the steps in a row, an optional #tabs
	     row, then the current step's heading and content and its #actions.
	     `fill`: as tall as the screen, with a compact header, the content
	     scrolling between the steps and a fixed footer (no step heading). -->
	<Dialog v-model:open="open" :size="size" :dismissible="dismissible" :bare="fill">
		<div v-if="fill" class="step-dialog-fill flex h-[calc(100dvh-2rem)] max-h-[60rem] flex-col">
			<header class="flex items-center gap-3 px-4 pb-3 pt-4 sm:px-5">
				<span class="flex size-8 shrink-0 items-center justify-center rounded-full bg-surface-gray-2" aria-hidden="true">
					<span :class="[icon, 'size-4 text-ink-gray-7']" />
				</span>
				<div class="min-w-0 flex-1">
					<Dialog.Title as-child>
						<h2 class="text-lg font-semibold text-ink-gray-9">{{ title }}</h2>
					</Dialog.Title>
					<p v-if="subtitle" class="truncate text-p-xs text-ink-gray-6">{{ subtitle }}</p>
				</div>
				<Dialog.Close as-child>
					<Button variant="ghost" icon="lucide-x" label="Close" :disabled="!dismissible" />
				</Dialog.Close>
			</header>
			<div class="px-4 sm:px-5">
				<StepBar v-model="step" :steps="steps" />
			</div>
			<slot name="tabs" />
			<div ref="body" class="min-h-0 flex-1 overflow-y-auto border-t border-outline-gray-1 px-4 py-4 text-sm sm:px-5">
				<slot />
			</div>
			<footer class="flex flex-wrap items-center justify-end gap-2 border-t border-outline-gray-1 px-4 py-3 sm:px-5">
				<slot name="actions" />
			</footer>
		</div>

		<template v-if="!fill" #title>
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

		<div v-if="!fill" class="-mt-2 flex flex-col gap-4">
			<StepBar v-model="step" :steps="steps" />
			<slot name="tabs" />
			<div>
				<h3 class="text-base font-semibold text-ink-gray-9">{{ heading }}</h3>
				<p v-if="description" class="mt-0.5 text-p-sm text-ink-gray-6">{{ description }}</p>
			</div>
			<div ref="body" class="-mx-1 max-h-[calc(100vh-25rem)] min-h-[12rem] overflow-y-auto px-1 pb-1">
				<slot />
			</div>
		</div>

		<template v-if="!fill" #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<slot name="actions" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from "vue";
import { Button, Dialog } from "frappe-ui";
import StepBar from "./StepBar.vue";

defineProps({
	title: { type: String, required: true },
	subtitle: { type: String, default: "" },
	icon: { type: String, required: true },
	steps: { type: Array, required: true }, // [{ value, label, done, disabled }]
	heading: { type: String, default: "" }, // of the current step (not shown with `fill`)
	description: { type: String, default: "" },
	dismissible: { type: Boolean, default: true }, // false while a run is in progress
	size: { type: String, default: "4xl" }, // Dialog size
	fill: { type: Boolean, default: false }, // as tall as the screen
});
const open = defineModel("open", { type: Boolean, required: true });
const step = defineModel("step", { type: String, required: true });

// A new step starts at its top, not where the last one was scrolled to
const body = ref(null);
watch(step, () => body.value?.scrollTo({ top: 0 }));
</script>

<style>
/* A `fill` dialog sizes itself to the screen: drop the dialog card's margins */
[data-slot="content"]:has(> .step-dialog-fill) {
	margin-top: 0 !important;
	margin-bottom: 0 !important;
}
</style>
