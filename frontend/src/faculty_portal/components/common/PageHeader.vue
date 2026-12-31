<template>
	<!-- Page title card (as on the old portal), with room for page-level controls -->
	<header class="fp-card fp-fade flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-5">
		<div class="min-w-0">
			<h1 class="text-2xl-bold text-ink-gray-9">{{ title }}</h1>
			<p v-if="description" class="mt-0.5 text-p-sm text-ink-gray-6">{{ description }}</p>
		</div>
		<div v-if="$slots.actions" class="flex flex-wrap items-center gap-2">
			<slot name="actions" />
		</div>
	</header>
</template>

<script setup>
defineProps({
	title: { type: String, required: true },
	description: { type: String, default: "" },
});
</script>
