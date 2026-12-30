<template>
	<div class="flex flex-1 flex-col items-center justify-center gap-2.5 text-center" :class="compact ? 'px-4 py-8' : 'px-3 py-14'">
		<div class="rounded-full bg-surface-gray-2 p-3" :class="ok ? 'text-pp-success' : 'text-ink-gray-5'">
			<span :class="[icon, 'block size-6']" aria-hidden="true" />
		</div>
		<p class="text-base-medium text-ink-gray-7">{{ title }}</p>
		<p v-if="description" class="max-w-md text-p-sm text-ink-gray-5">{{ description }}</p>
		<div v-if="$slots.action" class="mt-1">
			<slot name="action" />
		</div>
	</div>
</template>

<script setup>
defineProps({
	title: { type: String, required: true },
	description: { type: String, default: "" },
	// lucide-* class
	icon: { type: String, default: "lucide-inbox" },
	// Smaller padding, for an empty region inside a card
	compact: { type: Boolean, default: false },
	// A good-news empty state ("No dues"): the icon takes the success colour
	ok: { type: Boolean, default: false },
});
</script>
