<template>
	<!-- Faculty in order, the first is the lead faculty: frappe-ui's
	     MultiEmailInput with Faculty search (name, email, Faculty ID and photo)
	     as its suggestions. Only a suggestion can be added, never free text. -->
	<MultiEmailInput
		:model-value="ids"
		:options="options"
		:loading="loading"
		:label="label"
		:description="description"
		:error="error"
		:required="required"
		placeholder="Search faculty by name, email or Faculty ID"
		empty-text="No faculty found"
		loading-text="Searching…"
		:validate="onlySuggestions"
		@update:model-value="update"
		@update:query="search"
	>
		<template #tag="{ value, index, removeTag }">
			<Avatar :image="info(value).avatar || undefined" :label="info(value).label" size="xs" />
			<span class="truncate" :title="tagTitle(value)">{{ info(value).label }}</span>
			<span v-if="index === 0 && ids.length > 1" class="rounded-1 bg-surface-blue-2 px-1 text-2xs text-ink-blue-7">Lead</span>
			<button
				type="button"
				class="inline-flex shrink-0 items-center justify-center rounded-1 text-ink-gray-7 hover:text-ink-gray-9"
				:aria-label="`Remove ${info(value).label}`"
				@click="removeTag"
			>
				<span class="lucide-x size-3" aria-hidden="true" />
			</button>
		</template>
		<template #item-label="{ item }">
			<div class="min-w-0">
				<div class="truncate text-ink-gray-8">{{ item.label }}</div>
				<div class="truncate text-p-xs text-ink-gray-5">{{ subline(item) }}</div>
			</div>
		</template>
	</MultiEmailInput>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Avatar, debounce } from "frappe-ui";
import { MultiEmailInput } from "frappe-ui/experimental";
import { BULK, get } from "../api.js";

const props = defineProps({
	modelValue: { type: Array, required: true }, // faculty ids, lead first
	names: { type: Object, default: () => ({}) }, // id -> name; added faculty are written here
	label: { type: String, default: "" },
	description: { type: String, default: "" },
	error: { type: String, default: "" },
	required: { type: Boolean, default: false },
});
const emit = defineEmits(["update:modelValue"]);

const SEARCH = `${BULK}.search_faculty`;
const options = ref([]);
const loading = ref(false);
// id -> { label, email, faculty_id, avatar } of every faculty seen
const known = reactive({});
let seq = 0;

// MultiEmailInput compares values as text; Faculty ids can be numbers
const ids = computed(() => props.modelValue.map(String));
const info = (id) => known[id] || { label: props.names[id] || id };
const subline = (f) => [f.email, f.faculty_id && `ID ${f.faculty_id}`].filter(Boolean).join(" · ") || "No email or Faculty ID";
const tagTitle = (id) => [info(id).label, subline(info(id))].join(" · ");
// Typed text is a search, not a faculty: only suggestions are added
const onlySuggestions = () => false;

const remember = (rows) => rows.forEach((r) => (known[r.value] = r));

// The faculty already picked (the class's own) come without email or photo
watch(
	ids,
	async (list) => {
		const missing = list.filter((id) => !known[id]);
		if (!missing.length) return;
		try {
			remember(await get(SEARCH, { ids: JSON.stringify(missing) }));
		} catch {
			// The chips keep showing the names
		}
	},
	{ immediate: true },
);

const search = debounce(async (query) => {
	const id = ++seq;
	loading.value = true;
	try {
		const rows = await get(SEARCH, { txt: query || "" });
		if (id !== seq) return;
		remember(rows);
		options.value = rows;
	} catch {
		if (id === seq) options.value = [];
	} finally {
		if (id === seq) loading.value = false;
	}
}, 250);

function update(list) {
	for (const id of list) {
		// eslint-disable-next-line vue/no-mutating-props -- a shared lookup of labels, not state
		if (known[id] && !props.names[id]) props.names[id] = known[id].label;
	}
	emit("update:modelValue", list);
}
</script>
