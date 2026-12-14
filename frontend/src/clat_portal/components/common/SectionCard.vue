<template>
	<!-- A titled card (frappe-ui has no Card): title, optional description, body, actions row -->
	<section class="rounded-6 border border-outline-gray-1 bg-surface-base p-4 shadow-sm sm:p-6">
		<header v-if="title || $slots.title" class="mb-4 flex flex-wrap items-center justify-between gap-2">
			<div class="min-w-0">
				<h2 class="clat-serif text-xl-semibold text-ink-gray-9">
					<slot name="title">{{ title }}</slot>
				</h2>
				<p v-if="description" class="mt-1 text-p-sm text-ink-gray-5">{{ description }}</p>
			</div>
			<slot name="header-right" />
		</header>
		<slot />
		<div v-if="$slots.actions" class="mt-5 flex flex-wrap items-center gap-2">
			<slot name="actions" />
		</div>
	</section>
</template>

<script setup>
defineProps({
	title: { type: String, default: "" },
	description: { type: String, default: "" },
});
</script>
