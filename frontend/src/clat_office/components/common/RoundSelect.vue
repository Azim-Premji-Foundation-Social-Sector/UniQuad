<template>
	<FormControl
		type="select"
		:model-value="modelValue || ALL"
		:options="options"
		:label="label"
		class="w-full sm:w-80"
		@update:model-value="$emit('update:modelValue', $event === ALL ? '' : $event)"
	/>
</template>

<script setup>
import { FormControl } from "frappe-ui";
import { computed } from "vue";
import { session } from "../../stores/session";

defineProps({
	modelValue: { type: String, default: "" },
	label: { type: String, default: "" },
});
defineEmits(["update:modelValue"]);
const ALL = "__all__";
const options = computed(() => [
	{ label: "All rounds", value: ALL },
	...session.boot.rounds.map((r) => ({ label: r.status === "Active" ? r.name : `${r.name} (${r.status})`, value: r.name })),
]);
</script>
