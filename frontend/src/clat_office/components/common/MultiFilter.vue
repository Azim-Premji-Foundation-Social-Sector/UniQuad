<template>
	<!-- A list filter where several values can be ticked; nothing ticked: no filter. The choices are
	     `options`, or the records of a `doctype`, searched on the server. -->
	<MultiSelect
		v-model:open="open"
		v-model:query="query"
		:model-value="modelValue"
		:options="choices"
		:filterable="!doctype"
		:loading="links.loading"
		:label="label || undefined"
		:title="modelValue.length > 1 ? modelValue.map(labelOf).join(', ') : undefined"
		placeholder="Search…"
		empty-text="No match"
		class="w-full"
		@update:model-value="$emit('update:modelValue', $event)"
	>
		<template #summary>{{ !modelValue.length ? placeholder : modelValue.length === 1 ? labelOf(modelValue[0]) : `${modelValue.length} selected` }}</template>
		<template #footer>
			<div class="flex items-center justify-between gap-2 border-t border-outline-gray-1 px-2 py-1.5">
				<Button variant="ghost" size="sm" label="Clear" :disabled="!modelValue.length" @click="$emit('update:modelValue', [])" />
				<Button v-if="unticked.length" variant="ghost" size="sm" :label="doctype || query.trim() ? 'Select all shown' : 'Select all'" @click="$emit('update:modelValue', [...modelValue, ...unticked])" />
			</div>
		</template>
	</MultiSelect>
</template>

<script setup>
import { Button, MultiSelect } from "frappe-ui";
import { computed, onScopeDispose, reactive, ref, watch } from "vue";
import { useLinkSearch } from "../../composables/useLinkSearch";

const props = defineProps({
	modelValue: { type: Array, default: () => [] }, // ticked values
	options: { type: Array, default: () => [] }, // [{ label, value }]
	doctype: { type: String, default: "" }, // a Link filter: its records instead of `options`
	label: { type: String, default: "" },
	placeholder: { type: String, default: "Any" }, // shown while nothing is ticked
});
defineEmits(["update:modelValue"]);

const open = ref(false);
const query = ref("");
const links = useLinkSearch(() => props.doctype);
// titles of every record seen, so a ticked one keeps its name when another search no longer lists it
const titles = reactive({});
watch(() => links.results, (rows) => rows.forEach((r) => (titles[r.value] = r.label)));

const known = computed(() => Object.fromEntries(props.options.map((o) => [o.value, o.label])));
const labelOf = (v) => known.value[v] ?? titles[v] ?? v;
const source = computed(() => (props.doctype ? links.results : props.options));
// ticked values that the choices do not hold (another search, an old address) stay in view to untick
const choices = computed(() => {
	const here = new Set(source.value.map((o) => o.value));
	const q = query.value.trim();
	return [...(q ? [] : props.modelValue.filter((v) => !here.has(v)).map((v) => ({ label: labelOf(v), value: v }))), ...source.value];
});
const unticked = computed(() => {
	const q = props.doctype ? "" : query.value.trim().toLowerCase();
	return source.value.filter((o) => !props.modelValue.includes(o.value) && (!q || `${o.label} ${o.value}`.toLowerCase().includes(q))).map((o) => o.value);
});

let timer;
watch(query, (q) => {
	if (!props.doctype || !open.value) return;
	clearTimeout(timer);
	timer = setTimeout(() => links.search(q.trim()), 250);
});
watch(open, (o) => {
	if (o) return props.doctype && links.search("");
	clearTimeout(timer);
	query.value = "";
});
onScopeDispose(() => clearTimeout(timer));
// a value from the address: fetch the list for its title
if (props.doctype && props.modelValue.length) links.search("");
</script>
