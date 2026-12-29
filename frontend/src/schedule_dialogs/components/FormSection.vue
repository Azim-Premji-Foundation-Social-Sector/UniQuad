<template>
	<!-- One titled part of a dialog step. -->
	<section class="flex flex-col gap-2.5 border-t border-outline-gray-1 pt-4 first:border-t-0 first:pt-0" :aria-labelledby="id">
		<div class="flex flex-wrap items-end justify-between gap-2">
			<div class="min-w-0">
				<h4 :id="id" class="text-sm font-semibold text-ink-gray-9">{{ title }}</h4>
				<p v-if="description" class="text-p-xs text-ink-gray-6">{{ description }}</p>
			</div>
			<slot name="actions" />
		</div>
		<slot />
	</section>
</template>

<script setup>
import { useId } from "vue";

defineProps({
	title: { type: String, required: true },
	description: { type: String, default: "" },
});
const id = useId();
</script>
