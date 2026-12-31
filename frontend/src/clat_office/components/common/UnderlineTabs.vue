<template>
	<!-- Pathways-style tabs: a maroon line under the active tab, optional icon and count; scrolls on phones.
	     Arrow keys move between tabs (WAI-ARIA tabs pattern). -->
	<div
		class="overflow-x-auto"
		:class="variant === 'bar' ? 'rounded-xl border border-outline-gray-2 bg-surface-base px-2 shadow-sm' : 'border-b border-outline-gray-2'"
	>
		<div role="tablist" class="flex min-w-max gap-1">
			<button
				v-for="(t, i) in options"
				:key="t.value"
				:ref="(el) => (buttons[i] = el)"
				type="button"
				role="tab"
				:aria-selected="model === t.value"
				:tabindex="model === t.value ? 0 : -1"
				class="flex items-center gap-2 whitespace-nowrap border-b-2 px-3 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-clat-accent/40"
				:class="[
					small ? 'py-2' : 'py-3',
					variant === 'line' ? '-mb-px' : '',
					model === t.value ? 'border-clat-accent text-clat-accent' : 'border-transparent text-ink-gray-6 hover:border-outline-gray-3 hover:text-ink-gray-9',
				]"
				@click="model = t.value"
				@keydown.right.prevent="move(i, 1)"
				@keydown.left.prevent="move(i, -1)"
			>
				<span v-if="t.icon" :class="[t.icon, 'size-4']" aria-hidden="true" />
				{{ t.label }}
				<span
					v-if="t.count"
					class="rounded-full px-1.5 text-[11px] font-semibold"
					:class="t.countTone === 'red' ? 'bg-surface-red-2 text-ink-red-4' : 'bg-surface-amber-2 text-ink-amber-4'"
				>{{ t.count }}</span>
			</button>
		</div>
	</div>
</template>

<script setup>
const props = defineProps({
	// [{ value, label, icon?: "lucide-…", count?: number, countTone?: "amber" | "red" }]
	options: { type: Array, required: true },
	small: { type: Boolean, default: false },
	variant: { type: String, default: "bar" }, // "bar": white bar on the page · "line": underline only (inside a card)
});
const model = defineModel({ type: String, required: true });
const buttons = [];

function move(i, dir) {
	const n = props.options.length;
	const next = (i + dir + n) % n;
	model.value = props.options[next].value;
	buttons[next]?.focus();
}
</script>
