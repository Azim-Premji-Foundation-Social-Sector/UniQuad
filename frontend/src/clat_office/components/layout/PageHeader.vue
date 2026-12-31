<template>
	<!-- White title bar across the page (as Pathways): breadcrumb, title, subtitle, actions on the right -->
	<div class="-mx-4 mb-5 border-b border-outline-gray-2 bg-surface-base px-4 py-3 sm:-mx-6 sm:mb-6 sm:px-6 sm:py-4">
		<div class="flex flex-wrap items-start justify-between gap-3">
			<div class="min-w-0">
				<nav v-if="crumbs.length" aria-label="Breadcrumb" class="mb-0.5 flex flex-wrap items-center gap-1 text-xs text-ink-gray-5">
					<template v-for="(c, i) in crumbs" :key="i">
						<span v-if="i" class="lucide-chevron-right size-3 text-ink-gray-4" aria-hidden="true" />
						<RouterLink v-if="c.to" :to="c.to" class="font-medium text-clat-accent hover:underline">{{ c.label }}</RouterLink>
						<span v-else aria-current="page">{{ c.label }}</span>
					</template>
				</nav>
				<div class="flex flex-wrap items-center gap-2">
					<h1 class="clat-heading break-words text-xl font-bold text-ink-gray-9 sm:text-2xl sm:font-bold">{{ title }}</h1>
					<slot name="badge" />
				</div>
				<p v-if="subtitle" class="mt-0.5 text-sm text-ink-gray-5">{{ subtitle }}</p>
				<slot name="meta" />
			</div>
			<div class="flex flex-wrap items-center gap-2">
				<slot name="actions" />
			</div>
		</div>
	</div>
</template>

<script setup>
defineProps({
	title: { type: String, required: true },
	subtitle: { type: String, default: "" },
	crumbs: { type: Array, default: () => [] }, // [{ label, to? }]
});
</script>
