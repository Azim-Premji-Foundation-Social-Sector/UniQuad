<template>
	<!-- Dashboard panel: a plain title and one line on what the block answers, then the content -->
	<section class="flex min-w-0 flex-col rounded-xl border border-outline-gray-2 bg-surface-base shadow-sm">
		<header class="flex flex-wrap items-start justify-between gap-x-4 gap-y-3 px-4 pb-4 pt-5 sm:px-6">
			<div class="min-w-0">
				<h2 class="clat-heading text-[1.0625rem] font-bold leading-6 text-ink-gray-9"><slot name="title">{{ title }}</slot></h2>
				<p v-if="description" class="mt-0.5 text-sm text-ink-gray-7">{{ description }}</p>
			</div>
			<div v-if="$slots.actions" class="flex items-center gap-2 max-sm:has-[input]:w-full"><slot name="actions" /></div>
		</header>
		<slot />
	</section>
</template>

<script setup>
defineProps({
	title: { type: String, default: "" },
	description: { type: String, default: "" },
});
</script>
