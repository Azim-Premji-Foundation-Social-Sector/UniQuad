<template>
	<!-- Academic Year and Term, the class filters, and Search. Nothing reaches
	     the calendar until Search is pressed. -->
	<form
		class="rounded-xl border border-outline-gray-2 bg-surface-white p-4 shadow-sm sm:p-5"
		aria-label="Time Table filters"
		:aria-busy="optionsLoading || searching"
		@submit.prevent="emit('search')"
	>
		<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
			<Field id="tt-year" label="Academic Year">
				<Select id="tt-year" v-model="year" :options="yearOptions" placeholder="Select year" />
			</Field>
			<Field id="tt-term" label="Term">
				<Select
					id="tt-term"
					v-model="term"
					:options="termOptions"
					placeholder="Select term"
					:disabled="!termOptions.length"
				/>
			</Field>
			<div class="flex items-end pb-1 sm:col-span-2">
				<div v-if="optionsLoading" class="flex items-center gap-2 text-p-sm text-ink-gray-6" role="status">
					<span class="lucide-rotate-cw size-3.5 animate-spin" aria-hidden="true" />
					<span>Loading filter options…</span>
				</div>
				<p v-else-if="!term" class="text-p-sm text-ink-gray-5">
					Choose an Academic Year and Term to enable programme, course, and faculty filters.
				</p>
			</div>
		</div>

		<div class="mt-3.5 grid grid-cols-1 gap-3 border-t border-outline-gray-1 pt-3.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5">
			<Field id="tt-programme" label="Programme">
				<Combobox
					id="tt-programme"
					v-model="filters.programme"
					:options="withAll(options.programmes, 'All programmes')"
					:placeholder="placeholder('All programmes')"
					:disabled="!ready"
				/>
			</Field>
			<Field id="tt-yearno" label="Year">
				<Select id="tt-yearno" v-model="filters.year_no" :options="yearNoOptions" :disabled="!ready" />
			</Field>
			<Field id="tt-section" label="Section">
				<Select
					id="tt-section"
					v-model="filters.section"
					:options="withAll(options.sections, 'All sections')"
					:disabled="!ready"
				/>
			</Field>
			<Field id="tt-course" label="Course">
				<Combobox
					id="tt-course"
					v-model="filters.course"
					:options="withAll(options.courses, 'All courses')"
					:placeholder="placeholder('All courses')"
					:disabled="!ready"
				/>
			</Field>
			<Field id="tt-faculty" label="Faculty">
				<Combobox
					id="tt-faculty"
					v-model="filters.faculty"
					:options="withAll(options.faculty, 'All faculty')"
					:placeholder="placeholder('All faculty')"
					:disabled="!ready"
				/>
			</Field>
		</div>

		<div class="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-outline-gray-1 pt-3.5">
			<div class="flex flex-wrap items-center gap-3">
				<Checkbox v-model="filters.combined_only" label="Combined classes only" :disabled="!ready" />
				<div v-if="optionsError" class="flex items-center gap-2 text-p-sm text-ink-red-4" role="alert">
					<span class="lucide-circle-alert size-4 shrink-0" aria-hidden="true" />
					<span>Could not load filter options. {{ optionsError }}</span>
					<Button label="Retry" variant="ghost" size="sm" @click="emit('retry-options')" />
				</div>
			</div>
			<div class="ml-auto flex items-center gap-2">
				<Button
					v-if="activeFilterCount"
					:label="`Clear filters (${activeFilterCount})`"
					variant="ghost"
					@click="emit('clear')"
				/>
				<Button
					type="submit"
					label="Search"
					icon-left="lucide-search"
					variant="solid"
					:loading="searching"
					:disabled="!term"
				/>
			</div>
		</div>
	</form>
</template>

<script setup>
import { computed, h } from "vue";
import { Button, Checkbox, Combobox, Select } from "frappe-ui";

const year = defineModel("year", { type: String });
const term = defineModel("term", { type: String });
const props = defineProps({
	filters: { type: Object, required: true }, // reactive, edited in place
	years: { type: Array, required: true },
	terms: { type: Array, required: true },
	options: { type: Object, required: true }, // get_filter_options()
	optionsLoading: { type: Boolean, default: false },
	optionsError: { type: String, default: "" },
	searching: { type: Boolean, default: false },
});
const emit = defineEmits(["search", "clear", "retry-options"]);

const yearOptions = computed(() =>
	props.years.map((y) => ({ value: y.value, label: y.current ? `${y.label} (current)` : y.label })),
);
const termOptions = computed(() =>
	props.terms
		.filter((t) => t.academic_year === year.value)
		.map((t) => ({ value: t.value, label: t.current ? `${t.label} (current)` : t.label })),
);
const yearNoOptions = computed(() => [
	{ value: "", label: "All years" },
	...(props.options.years || []).map((n) => ({ value: String(n), label: `Year ${n}` })),
]);
const ready = computed(() => Boolean(term.value) && !props.optionsLoading);
const activeFilterCount = computed(
	() => ["programme", "year_no", "section", "course", "faculty", "combined_only"].filter((k) => Boolean(props.filters[k])).length,
);

const withAll = (list, label) => [{ value: "", label }, ...(list || [])];
const placeholder = (label) => (props.optionsLoading ? "Loading…" : label);

/** A label above its control. */
function Field(p, { slots }) {
	return h("div", { class: "flex min-w-0 flex-col gap-1.5" }, [
		h("label", { for: p.id, class: "text-p-sm font-medium text-ink-gray-7" }, p.label),
		slots.default?.(),
	]);
}
Field.props = ["id", "label"];
</script>
