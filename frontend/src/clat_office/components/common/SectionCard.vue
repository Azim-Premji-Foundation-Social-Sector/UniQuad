<template>
	<!-- Pathways-style card: maroon title with an icon circle and a short accent line under it -->
	<section class="rounded-xl border border-outline-gray-2 bg-surface-base shadow-sm" :class="fill ? 'flex min-w-0 flex-col' : ''">
		<header v-if="title || $slots.title || $slots['header-right']" class="relative flex flex-wrap items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3 sm:px-5 sm:py-3.5">
			<div class="flex min-w-0 items-center gap-2.5">
				<div v-if="icon" class="flex size-9 shrink-0 items-center justify-center rounded-full bg-clat-accent-soft text-clat-accent">
					<span :class="[icon, 'size-[18px]']" aria-hidden="true" />
				</div>
				<div class="min-w-0">
					<h2 class="clat-heading text-lg font-bold leading-tight text-clat-accent"><slot name="title">{{ title }}</slot></h2>
					<p v-if="description" class="text-xs text-ink-gray-6">{{ description }}</p>
				</div>
			</div>
			<span class="absolute -bottom-px left-4 h-0.5 w-10 rounded-full bg-clat-accent sm:left-5" aria-hidden="true" />
			<!-- a search box in the header takes the full width on phones -->
			<div class="flex shrink-0 flex-wrap items-center gap-2 max-sm:has-[input]:w-full"><slot name="header-right" /></div>
		</header>
		<div v-if="fill" class="relative min-h-0 flex-1"><slot /></div>
		<div v-else class="px-4 py-4 sm:px-5"><slot /></div>
		<div v-if="$slots.actions" class="flex flex-wrap justify-end gap-2 border-t border-outline-gray-1 px-4 py-3 sm:px-5"><slot name="actions" /></div>
	</section>
</template>

<script setup>
defineProps({
	title: { type: String, default: "" },
	description: { type: String, default: "" },
	icon: { type: String, default: "" }, // lucide-* class
	fill: { type: Boolean, default: false }, // body fills the card height, no padding (the slot scrolls itself)
});
</script>
