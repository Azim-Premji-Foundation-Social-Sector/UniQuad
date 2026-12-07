<template>
	<!-- Search, Year / Term / Status filters, count and the grid / list switch. Active filters show as
	     removable chips. -->
	<div class="fp-card space-y-3 p-3 sm:p-4">
		<div class="flex flex-wrap items-center gap-2">
			<TextInput
				:model-value="search"
				class="min-w-0 flex-[1_1_240px]"
				placeholder="Search by course, code, programme or class…"
				aria-label="Search courses"
				@update:model-value="$emit('update:search', $event)"
			>
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</TextInput>
			<MultiSelect class="w-full sm:w-44" :model-value="years" :options="yearOptions.map(opt)" placeholder="All years" @update:model-value="$emit('update:years', $event)" />
			<MultiSelect class="w-full sm:w-52" :model-value="terms" :options="termOptions.map(opt)" placeholder="All terms" @update:model-value="$emit('update:terms', $event)" />
			<MultiSelect class="w-full sm:w-40" :model-value="statuses" :options="['Active', 'Closed'].map(opt)" placeholder="All statuses" @update:model-value="$emit('update:statuses', $event)" />
			<div class="ml-auto flex items-center gap-2">
				<span class="whitespace-nowrap text-sm text-ink-gray-6"><b class="text-ink-gray-9">{{ shown }}</b> / {{ total }} courses</span>
				<Button variant="ghost" icon="lucide-rotate-ccw" aria-label="Reset filters" title="Reset filters" @click="$emit('reset')" />
				<TabButtons
					:model-value="view"
					:options="[
						{ value: 'grid', label: 'Grid', icon: 'lucide-layout-grid' },
						{ value: 'list', label: 'List', icon: 'lucide-list' },
					]"
					@update:model-value="$emit('update:view', $event)"
				/>
			</div>
		</div>
		<div v-if="chips.length" class="flex flex-wrap items-center gap-1.5 text-xs">
			<span class="text-ink-gray-5">Active filters:</span>
			<button
				v-for="c in chips"
				:key="c.key"
				type="button"
				class="inline-flex items-center gap-1 rounded-full bg-fp-accent-soft px-2.5 py-1 font-medium text-fp-accent hover:bg-fp-accent-mid"
				:aria-label="`Remove filter ${c.label}`"
				@click="c.remove()"
			>
				{{ c.label }}<span class="lucide-x size-3" aria-hidden="true" />
			</button>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button, MultiSelect, TabButtons, TextInput } from "frappe-ui";

const props = defineProps({
	search: { type: String, default: "" },
	years: { type: Array, default: () => [] },
	terms: { type: Array, default: () => [] },
	statuses: { type: Array, default: () => [] },
	view: { type: String, default: "grid" },
	yearOptions: { type: Array, default: () => [] }, // [academic year]
	termOptions: { type: Array, default: () => [] }, // [academic term]
	shown: { type: Number, default: 0 },
	total: { type: Number, default: 0 },
});
const emit = defineEmits(["update:search", "update:years", "update:terms", "update:statuses", "update:view", "reset"]);

const opt = (v) => ({ label: v, value: v });
const without = (list, v) => list.filter((x) => x !== v);

const chips = computed(() => [
	...(props.search ? [{ key: "q", label: `Search: "${props.search}"`, remove: () => emit("update:search", "") }] : []),
	...props.years.map((y) => ({ key: "y" + y, label: `Year: ${y}`, remove: () => emit("update:years", without(props.years, y)) })),
	...props.terms.map((t) => ({ key: "t" + t, label: `Term: ${t}`, remove: () => emit("update:terms", without(props.terms, t)) })),
	...props.statuses.map((s) => ({ key: "s" + s, label: `Status: ${s}`, remove: () => emit("update:statuses", without(props.statuses, s)) })),
]);
</script>
