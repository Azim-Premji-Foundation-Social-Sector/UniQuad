<template>
	<!-- `multiple`: a filter, several rounds can be ticked (an array); otherwise one round's name -->
	<MultiFilter v-if="multiple" :model-value="modelValue" :options="rounds" :label="label" placeholder="All rounds" @update:model-value="$emit('update:modelValue', $event)" />
	<FormControl
		v-else
		type="select"
		:model-value="modelValue || (allOption ? ALL : undefined)"
		:placeholder="allOption ? undefined : 'Choose a round'"
		:options="options"
		:label="label"
		class="w-full sm:w-80"
		@update:model-value="$emit('update:modelValue', $event === ALL ? '' : $event)"
	/>
</template>

<script setup>
import { FormControl } from "frappe-ui";
import { computed } from "vue";
import MultiFilter from "./MultiFilter.vue";
import { session } from "../../stores/session";

const props = defineProps({
	modelValue: { type: [String, Array], default: "" },
	label: { type: String, default: "" },
	allOption: { type: Boolean, default: true }, // "All rounds" (filters); off where one round is needed
	multiple: { type: Boolean, default: false },
});
defineEmits(["update:modelValue"]);
const ALL = "__all__";
const rounds = computed(() => session.boot.rounds.map((r) => ({ label: r.status === "Active" ? r.name : `${r.name} (${r.status})`, value: r.name })));
const options = computed(() => [...(props.allOption ? [{ label: "All rounds", value: ALL }] : []), ...rounds.value]);
</script>
