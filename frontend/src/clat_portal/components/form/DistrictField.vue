<template>
	<!-- District: a dropdown of the chosen state's districts; "Other (type it)" opens a text box for a
	     district not in the list (new districts). Outside India / no state: a text box. -->
	<div :data-error="portal.errors.district ? 1 : undefined">
		<FormControl
			v-if="list.length"
			type="combobox"
			label="District"
			:options="[...list, OTHER]"
			:model-value="choice"
			placeholder="Type to search…"
			:disabled="locked"
			:description="portal.draft.state ? '' : 'Choose the State first'"
			@update:model-value="pick"
		/>
		<FormControl
			v-if="!list.length || choice === OTHER"
			class="mt-2"
			type="text"
			:label="list.length ? 'Type the district' : 'District'"
			:model-value="typed"
			:maxlength="100"
			:disabled="locked"
			:error="portal.errors.district || undefined"
			@update:model-value="type"
		/>
	</div>
</template>

<script setup>
import { FormControl } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { districtsOf } from "../../config/schema";
import { portal } from "../../stores/portal";

defineProps({ locked: { type: Boolean, default: false } });
const emit = defineEmits(["changed"]);
const OTHER = "Other (type it)";
const list = computed(() => districtsOf(portal.draft.state));
const value = computed(() => portal.draft.district || "");
// a saved district that is not in the list (typed earlier) shows as Other + the text
const other = ref(!!value.value && !list.value.includes(value.value));
const choice = computed(() => (other.value ? OTHER : value.value));
const typed = computed(() => (list.value.includes(value.value) ? "" : value.value));

function set(v) {
	portal.draft.district = v;
	delete portal.errors.district;
	emit("changed", "district");
}
function pick(v) {
	other.value = v === OTHER;
	set(other.value ? "" : v);
}
const type = (v) => set(String(v || "").replace(/\s+/g, " ").replace(/^\s/, ""));
// a new state: a district of the old state no longer fits
watch(() => portal.draft.state, (s, old) => {
	if (old === undefined || s === old) return;
	other.value = false;
	if (value.value && !districtsOf(s).includes(value.value)) set("");
});
</script>
