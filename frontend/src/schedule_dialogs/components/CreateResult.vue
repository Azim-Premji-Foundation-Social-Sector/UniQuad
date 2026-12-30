<template>
	<!-- What a create made: a heading, the counts and a note. The dialog's
	     footer has the next steps (Open in Time Table, Done). -->
	<div class="flex min-h-full flex-col items-center justify-center gap-5 px-4 py-10 text-center" role="status">
		<span
			class="flex size-12 items-center justify-center rounded-full"
			:class="warnings ? 'bg-surface-amber-2 text-ink-amber-7' : 'bg-surface-green-2 text-ink-green-7'"
			aria-hidden="true"
		>
			<span :class="[warnings ? 'lucide-circle-alert' : 'lucide-circle-check', 'size-6']" />
		</span>
		<div>
			<div class="text-lg font-semibold text-ink-gray-9">{{ title }}</div>
			<p v-if="subtitle" class="mt-0.5 text-p-sm text-ink-gray-6">{{ subtitle }}</p>
		</div>
		<dl class="grid w-full max-w-xl grid-cols-2 gap-2 sm:grid-cols-4">
			<div v-for="d in details" :key="d.label" class="rounded-5 border border-outline-gray-2 px-3 py-2 text-left" :title="d.hint">
				<dt class="text-p-xs text-ink-gray-6">{{ d.label }}</dt>
				<dd class="text-lg font-semibold tabular-nums text-ink-gray-9">{{ d.value ?? 0 }}</dd>
			</div>
		</dl>
		<p v-if="note" class="max-w-lg text-p-xs text-ink-gray-6">{{ note }}</p>
	</div>
</template>

<script setup>
defineProps({
	title: { type: String, required: true },
	subtitle: { type: String, default: "" },
	warnings: { type: Boolean, default: false }, // some sessions were created with warnings
	details: { type: Array, default: () => [] }, // [{ label, value, hint }]
	note: { type: String, default: "" },
});
</script>
