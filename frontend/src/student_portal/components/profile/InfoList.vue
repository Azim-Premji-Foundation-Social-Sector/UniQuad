<template>
	<!-- Label / value pairs; empty values show "—" -->
	<dl class="grid grid-cols-1 gap-x-6 gap-y-3" :class="cols === 2 ? 'min-[480px]:grid-cols-2' : ''">
		<div v-for="f in fields" :key="f.label" class="min-w-0" :class="f.wide ? 'min-[480px]:col-span-2' : ''">
			<dt class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">{{ f.label }}</dt>
			<dd class="mt-0.5 whitespace-pre-line break-words text-sm text-ink-gray-9">{{ f.value || "—" }}</dd>
		</div>
	</dl>
</template>

<script setup>
defineProps({
	// [{ label, value, wide? }]
	fields: { type: Array, default: () => [] },
	cols: { type: Number, default: 2 },
});
</script>
