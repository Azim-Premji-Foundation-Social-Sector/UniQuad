<template>
	<!-- A desk Link field as a frappe-ui Combobox: searches the doctype on the
	     server as you type (search_link), with a clear button when a value is set. -->
	<Combobox
		v-model:query="query"
		:model-value="modelValue || null"
		:options="options"
		:loading="loading"
		:filterable="false"
		trigger="button"
		:placeholder="placeholder"
		:label="label"
		:description="description"
		:error="error"
		:required="required"
		:size="size"
		:disabled="disabled"
		:empty-text="searchError || emptyText"
		:aria-label="ariaLabel || label || placeholder"
		class="w-full"
		@update:model-value="pick"
		@update:open="onOpen"
		@update:query="onQuery"
	>
		<template v-if="icon" #prefix>
			<span :class="[icon, 'size-4 shrink-0 text-ink-gray-5']" aria-hidden="true" />
		</template>
		<template #item-label="{ item }">
			<div class="flex min-w-0 flex-col">
				<span class="truncate">{{ item.label }}</span>
				<span v-if="item.description" class="truncate text-p-xs text-ink-gray-5">{{ item.description }}</span>
			</div>
		</template>
		<template v-if="$slots['item-suffix']" #item-suffix="{ item }">
			<slot name="item-suffix" :item="item" />
		</template>
		<template #suffix>
			<button
				v-if="modelValue && clearable && !disabled"
				type="button"
				class="-mr-1 flex size-5 shrink-0 items-center justify-center rounded-1 text-ink-gray-5 hover:bg-surface-gray-3 hover:text-ink-gray-8"
				:aria-label="`Clear ${label || placeholder}`"
				@click.stop="pick(null)"
				@pointerdown.stop
			>
				<span class="lucide-x size-3.5" aria-hidden="true" />
			</button>
			<span v-else class="lucide-chevron-down size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
		</template>
	</Combobox>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Combobox, debounce } from "frappe-ui";
import { errorText, searchLink } from "../api.js";

const props = defineProps({
	doctype: { type: String, required: true },
	modelValue: { type: String, default: "" },
	filters: { type: Object, default: null },
	placeholder: { type: String, default: "Search" },
	label: { type: String, default: "" },
	description: { type: String, default: "" },
	error: { type: String, default: "" },
	required: { type: Boolean, default: false },
	size: { type: String, default: "sm" },
	disabled: { type: Boolean, default: false },
	clearable: { type: Boolean, default: true },
	icon: { type: String, default: "" },
	ariaLabel: { type: String, default: "" },
	emptyText: { type: String, default: "No results" },
	initialLabel: { type: String, default: "" }, // label of the starting value
	exclude: { type: Array, default: () => [] }, // values shown as already added
});
const emit = defineEmits(["update:modelValue", "select", "open"]);

const query = ref("");
const results = ref([]);
const loading = ref(false);
const searchError = ref("");
const known = reactive(new Map()); // value -> option, so the trigger keeps its label

watch(
	() => [props.modelValue, props.initialLabel],
	([value, label]) => {
		if (value && label && !known.has(value)) known.set(value, { value, label });
	},
	{ immediate: true },
);

const options = computed(() => {
	const byValue = new Map(results.value.map((o) => [o.value, o]));
	const value = props.modelValue;
	if (value && !byValue.has(value)) byValue.set(value, known.get(value) || { value, label: value });
	return [...byValue.values()].map((o) =>
		props.exclude.includes(o.value) ? { ...o, disabled: true, description: "Already added" } : o,
	);
});

let seq = 0;
async function search(text) {
	const id = ++seq;
	loading.value = true;
	searchError.value = "";
	try {
		const rows = await searchLink(props.doctype, text, props.filters);
		if (id !== seq) return;
		results.value = rows;
		rows.forEach((o) => known.set(o.value, o));
	} catch (e) {
		if (id === seq) {
			results.value = [];
			searchError.value = `Could not search: ${errorText(e)}`;
		}
	} finally {
		if (id === seq) loading.value = false;
	}
}
const onQuery = debounce((text) => search(text), 250);

function onOpen(open) {
	emit("open", open);
	if (!open) return;
	query.value = "";
	search("");
}

function pick(value) {
	emit("update:modelValue", value || "");
	emit("select", value ? known.get(value) || { value, label: value } : null);
}
</script>
