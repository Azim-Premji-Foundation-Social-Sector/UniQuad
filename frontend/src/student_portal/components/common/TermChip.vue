<template>
	<!-- The academic term a page is limited to (e.g. "Term I - AY 2026-2027") -->
	<span class="inline-flex items-center gap-1.5 rounded-full bg-sp-accent-soft px-3 py-1 text-sm-semibold text-sp-accent">
		<span class="lucide-calendar-range size-4 shrink-0" aria-hidden="true" />
		<span><span class="sr-only">Showing </span>{{ term }}</span>
	</span>
</template>

<script setup>
defineProps({
	term: { type: String, required: true },
});
</script>
