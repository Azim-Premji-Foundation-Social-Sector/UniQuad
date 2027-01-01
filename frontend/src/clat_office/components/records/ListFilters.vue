<template>
	<!-- The list's filters from the DocType's "In Standard Filter" fields (utils/listFilters.js).
	     The first `shown` are in view, plus any other one that has a value (e.g. from the address);
	     the rest are reached through Custom filter.
	     Custom filter: any field, operator and value (CustomFilterDialog). -->
	<div v-for="f in inView" :key="f.fieldname" class="w-full sm:w-48">
		<FilterInput :field="f" :values="values" />
	</div>
	<Button v-if="customFields.length" icon-left="lucide-filter" :label="custom.length ? `Custom filters (${custom.length})` : 'Custom filter'" @click="customOpen = true" />
	<Button v-if="active || custom.length" variant="ghost" icon-left="lucide-x" label="Clear filters" @click="$emit('clear')" />
	<CustomFilterDialog v-model:open="customOpen" v-model:rows="custom" :fields="customFields" />
</template>

<script setup>
import { Button, FormControl } from "frappe-ui";
import { computed, h, ref } from "vue";
import CustomFilterDialog from "./CustomFilterDialog.vue";
import MultiFilter from "../common/MultiFilter.vue";
import { emptyValue, isEmpty, isMulti, selectOptions, toList } from "../../utils/listFilters";

const props = defineProps({
	fields: { type: Array, required: true },
	values: { type: Object, required: true }, // reactive, keyed by fieldname; the page owns it
	active: { type: Boolean, default: false }, // any filter on: show Clear filters
	shown: { type: Number, default: 4 },
	customFields: { type: Array, default: () => [] }, // customFilterFields(meta.fields); empty hides Custom filter
});
const custom = defineModel("custom", { type: Array, default: () => [] }); // custom filter rows
const customOpen = ref(false);
defineEmits(["clear"]);
const inView = computed(() => props.fields.filter((f, i) => i < props.shown || !isEmpty(props.values[f.fieldname])));

// One filter, by field type: several values to tick, a date or a text
const FilterInput = (p) => {
	const f = p.field;
	const v = p.values;
	const set = (x) => (v[f.fieldname] = x);
	if (isMulti(f)) {
		const choices = f.fieldtype === "Link" ? { doctype: f.options } : { options: selectOptions(f) };
		return h(MultiFilter, { ...choices, label: f.label, modelValue: toList(v[f.fieldname]), "onUpdate:modelValue": set });
	}
	return h(FormControl, { type: f.fieldtype === "Date" ? "date" : "text", label: f.label, placeholder: "Any", modelValue: toList(v[f.fieldname])[0] ?? emptyValue(f), debounce: 300, "onUpdate:modelValue": set });
};
FilterInput.props = ["field", "values"];
</script>
