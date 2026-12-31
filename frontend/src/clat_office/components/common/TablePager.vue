<template>
	<!-- "Showing 1 to 10 of 41 entries" and the page buttons, under every office table -->
	<div class="flex flex-wrap items-center justify-between gap-3 border-t border-outline-gray-1 px-4 py-3 text-sm text-ink-gray-6">
		<p class="tabular-nums" aria-live="polite">
			<template v-if="total">Showing {{ start + 1 }} to {{ Math.min(start + size, total) }} of {{ total }} entries</template>
			<template v-else>Showing 0 entries</template>
			<slot />
		</p>
		<nav v-if="pages > 1" class="flex items-center gap-1 max-sm:w-full max-sm:justify-between" aria-label="Pages">
			<Button size="sm" label="Previous" :disabled="page === 1" @click="page--" />
			<div class="flex items-center gap-1">
				<template v-for="(p, i) in buttons" :key="i">
					<span v-if="p === GAP" class="px-1 text-ink-gray-4">…</span>
					<Button v-else size="sm" :variant="p === page ? 'solid' : 'subtle'" :label="String(p)" :aria-current="p === page ? 'page' : undefined" @click="page = p" />
				</template>
			</div>
			<Button size="sm" label="Next" :disabled="page === pages" @click="page++" />
		</nav>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed, watch } from "vue";

const props = defineProps({
	total: { type: Number, default: 0 }, // rows that match, on every page
	pageSize: { type: Number, default: 0 }, // 0: all rows on one page
});
const page = defineModel("page", { type: Number, default: 1 });

const GAP = "gap";
const size = computed(() => props.pageSize || props.total || 1);
const pages = computed(() => Math.max(1, Math.ceil(props.total / size.value)));
const start = computed(() => (page.value - 1) * size.value);
// 1 … 4 5 6 … 12
const buttons = computed(() => {
	const n = pages.value;
	const p = page.value;
	if (n <= 5) return Array.from({ length: n }, (_, i) => i + 1);
	const out = [1];
	if (p > 3) out.push(GAP);
	for (let i = Math.max(2, p - 1); i <= Math.min(n - 1, p + 1); i++) out.push(i);
	if (p < n - 2) out.push(GAP);
	out.push(n);
	return out;
});
// fewer rows than before (a delete, a filter): stay on the last page there is
watch(pages, (n) => page.value > n && (page.value = n));
</script>
