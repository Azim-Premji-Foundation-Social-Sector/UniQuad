<template>
	<!-- Pick one class (single) or several: search, Term / Programme / Section
	     filters, paging. Classes already added are listed but cannot be picked
	     again. The selection survives filter changes, so classes can be
	     collected across terms and programmes. -->
	<Dialog v-model:open="open" :title="single ? 'Select class' : 'Add classes'" size="3xl">
		<div class="flex flex-col gap-3">
			<p class="text-p-sm text-ink-gray-6">
				{{ single ? "Search and pick the class to schedule." : "Search and tick the classes to include." }}
			</p>
			<div class="grid gap-2 sm:grid-cols-4">
				<TextInput
					ref="searchInput"
					v-model="query"
					type="search"
					placeholder="Course or class ID"
					aria-label="Search course or class ID"
					:debounce="300"
					class="sm:col-span-4 lg:col-span-1"
				>
					<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
				</TextInput>
				<LinkCombobox
					v-for="f in FILTERS"
					:key="f.field"
					v-model="filters[f.field]"
					:doctype="f.doctype"
					:placeholder="f.placeholder"
					:initial-label="f.field === 'academic_term' ? defaultTermLabel : ''"
					:aria-label="f.placeholder"
					class="sm:col-span-4 md:col-span-1"
				/>
			</div>

			<div class="flex min-h-7 flex-wrap items-center justify-between gap-2">
				<Checkbox
					v-if="!single"
					:model-value="allShown"
					:indeterminate="someShown"
					:disabled="!selectable.length"
					label="Select all shown"
					@update:model-value="toggleAll"
				/>
				<span class="text-p-sm text-ink-gray-5" aria-live="polite">{{ status }}</span>
				<Button v-if="hasFilters" label="Clear filters" size="sm" variant="ghost" @click="clearFilters" />
			</div>

			<Alert v-if="error" theme="red" title="Could not list the classes" :description="error">
				<template #actions><Button label="Retry" size="sm" @click="load" /></template>
			</Alert>

			<div class="max-h-[min(26rem,calc(100vh-24rem))] min-h-[10rem] overflow-y-auto" :aria-busy="loading">
				<div v-if="loading && !rows.length" class="flex flex-col gap-2" aria-hidden="true">
					<Skeleton v-for="n in 4" :key="n" class="h-14 w-full rounded-4" />
				</div>
				<div
					v-else-if="!rows.length && !error"
					class="flex flex-col items-center gap-1 rounded-5 border border-dashed border-outline-gray-2 px-6 py-10 text-center"
					role="status"
				>
					<span class="lucide-search-x size-6 text-ink-gray-4" aria-hidden="true" />
					<div class="text-base-medium text-ink-gray-9">No classes found</div>
					<p class="text-p-sm text-ink-gray-6">Try a different search or clear the filters.</p>
				</div>

				<RadioGroup v-else-if="single" v-model="picked" padded aria-label="Classes">
					<Radio v-for="c in rows" :key="c.name" :value="c.name">
						<template #label><span class="text-base-medium text-ink-gray-9">{{ titleOf(c) }}</span></template>
						<template #description><ClassMeta :row="c" /></template>
					</Radio>
				</RadioGroup>

				<div v-else class="flex flex-col">
					<Checkbox
						v-for="c in rows"
						:key="c.name"
						:model-value="added.includes(c.name) || selected.has(c.name)"
						:disabled="added.includes(c.name)"
						padded
						@update:model-value="(on) => toggle(c, on)"
					>
						<template #label><span class="text-base-medium text-ink-gray-9">{{ titleOf(c) }}</span></template>
						<template #description><ClassMeta :row="c" :added="added.includes(c.name)" /></template>
					</Checkbox>
				</div>

				<div v-if="hasMore" class="flex justify-center pt-2">
					<Button label="Load more" size="sm" variant="outline" :loading="loading" @click="more" />
				</div>
			</div>
		</div>

		<template #actions>
			<div class="flex flex-wrap items-center justify-between gap-2">
				<span class="text-p-sm text-ink-gray-6">{{ footerText }}</span>
				<div class="flex gap-2">
					<Button label="Cancel" @click="open = false" />
					<Button variant="solid" :label="primaryLabel" :disabled="!pickedNames.length" @click="submit" />
				</div>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, h, nextTick, reactive, ref, watch } from "vue";
import { Alert, Badge, Button, Checkbox, Dialog, Radio, RadioGroup, Skeleton, TextInput } from "frappe-ui";
import { errorText, listClasses } from "../api.js";
import LinkCombobox from "./LinkCombobox.vue";

const props = defineProps({
	single: { type: Boolean, default: false },
	current: { type: String, default: "" }, // the class picked now (single)
	added: { type: Array, default: () => [] }, // classes already in the dialog
	defaultTerm: { type: String, default: "" },
	defaultTermLabel: { type: String, default: "" },
});
const open = defineModel("open", { type: Boolean, default: false });
const emit = defineEmits(["pick"]); // (names)

const PAGE = 20;
const FILTERS = [
	{ field: "academic_term", doctype: "Academic Term", placeholder: "All terms" },
	{ field: "programme", doctype: "Programme", placeholder: "All programmes" },
	{ field: "section", doctype: "Section", placeholder: "All sections" },
];

const query = ref("");
const filters = reactive({ academic_term: "", programme: "", section: "" });
const limit = ref(PAGE);
const rows = ref([]);
const hasMore = ref(false);
const loading = ref(false);
const error = ref("");
const selected = reactive(new Map()); // name -> row (several)
const picked = ref(""); // name (single)
const searchInput = ref(null);

watch(open, async (v) => {
	if (!v) return;
	query.value = "";
	Object.assign(filters, { academic_term: props.defaultTerm || "", programme: "", section: "" });
	selected.clear();
	picked.value = props.current || "";
	reload();
	await nextTick();
	searchInput.value?.focus?.();
});

watch([query, () => ({ ...filters })], () => open.value && reload());

function reload() {
	limit.value = PAGE;
	load();
}

function more() {
	limit.value += PAGE;
	load();
}

let seq = 0;
async function load() {
	const id = ++seq; // only the latest search may show
	loading.value = true;
	error.value = "";
	const active = Object.fromEntries(Object.entries(filters).filter(([, v]) => v));
	try {
		const result = await listClasses({ query: query.value.trim(), filters: active, limit: limit.value });
		if (id !== seq) return;
		hasMore.value = result.length > limit.value;
		rows.value = result.slice(0, limit.value);
	} catch (e) {
		if (id === seq) error.value = errorText(e);
	} finally {
		if (id === seq) loading.value = false;
	}
}

const hasFilters = computed(() => !!query.value || Object.values(filters).some(Boolean));
function clearFilters() {
	query.value = "";
	Object.assign(filters, { academic_term: "", programme: "", section: "" });
}

// ---- selection (several)
const selectable = computed(() => rows.value.filter((c) => !props.added.includes(c.name)));
const shownPicked = computed(() => selectable.value.filter((c) => selected.has(c.name)).length);
const allShown = computed(() => selectable.value.length > 0 && shownPicked.value === selectable.value.length);
const someShown = computed(() => shownPicked.value > 0 && !allShown.value);

function toggle(row, on) {
	if (props.added.includes(row.name)) return;
	if (on) selected.set(row.name, row);
	else selected.delete(row.name);
}

function toggleAll(on) {
	selectable.value.forEach((c) => (on ? selected.set(c.name, c) : selected.delete(c.name)));
}

const pickedNames = computed(() => (props.single ? (picked.value ? [picked.value] : []) : [...selected.keys()]));

const status = computed(() => {
	if (loading.value && !rows.value.length) return "Loading…";
	return rows.value.length ? `${rows.value.length}${hasMore.value ? "+" : ""} shown` : "";
});
const footerText = computed(() => {
	if (props.single) return picked.value ? `Selected: ${picked.value}` : "No class selected";
	const n = selected.size;
	return n ? `${n} ${n === 1 ? "class" : "classes"} selected` : "No classes selected";
});
const primaryLabel = computed(() => {
	if (props.single) return "Select class";
	const n = selected.size;
	return n ? `Add ${n} ${n === 1 ? "class" : "classes"}` : "Add classes";
});

function submit() {
	if (!pickedNames.value.length) return;
	emit("pick", pickedNames.value);
	open.value = false;
}

const titleOf = (row) => row.course_name || row.course || row.name;

/** Under a class's title: its ID, section, programme, term and faculty. */
function ClassMeta({ row, added }) {
	const group = row.section || row.group_name || "";
	const dot = () => h("span", { class: "text-ink-gray-4", "aria-hidden": "true" }, "·");
	const parts = [h("span", { class: "font-mono text-p-xs text-ink-gray-7" }, row.name)];
	if (group) parts.push(h(Badge, { label: row.section ? `Sec ${group}` : group, size: "sm" }));
	if (added) parts.push(h(Badge, { label: "Added", size: "sm", theme: "blue" }));
	for (const text of [row.programme, row.academic_term]) {
		if (text) parts.push(dot(), h("span", null, text));
	}
	parts.push(dot(), h("span", { class: row.faculty_name ? "" : "text-ink-gray-4" }, row.faculty_name || "No faculty"));
	return h("span", { class: "flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-p-sm text-ink-gray-6" }, parts);
}
ClassMeta.props = ["row", "added"];
</script>
