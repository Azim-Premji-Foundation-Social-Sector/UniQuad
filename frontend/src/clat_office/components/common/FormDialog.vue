<template>
	<!-- Ask for a few values, then run `submit(values)`; a server refusal shows inside the dialog -->
	<Dialog v-model:open="open" :title="title" size="lg">
		<div class="space-y-3">
			<p v-if="message" class="text-p-base text-ink-gray-7">{{ message }}</p>
			<slot :values="values" />
			<FormControl
				v-for="f in fields"
				:key="f.name"
				v-model="values[f.name]"
				:type="f.type || 'text'"
				:label="f.label"
				:options="f.options"
				:required="f.required"
				:description="f.description"
				:rows="f.rows"
			/>
			<ErrorMessage v-if="error" :message="error" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" :theme="theme" :label="confirmLabel" :loading="busy" @click="confirm" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog, ErrorMessage, FormControl } from "frappe-ui";
import { ref, watch } from "vue";
import { errorMessage } from "../../../shared/clat/notify";

const props = defineProps({
	title: { type: String, required: true },
	message: { type: String, default: "" },
	// [{ name, label, type, options, required, default, description, rows }]
	fields: { type: Array, default: () => [] },
	confirmLabel: { type: String, default: "Save" },
	theme: { type: String, default: "gray" },
	submit: { type: Function, required: true }, // async (values) => void; throw to keep the dialog open
});
const open = defineModel("open", { type: Boolean, default: false });
const values = ref({});
const busy = ref(false);
const error = ref("");

watch(open, (o) => {
	if (!o) return;
	error.value = "";
	values.value = Object.fromEntries(props.fields.map((f) => [f.name, f.default ?? (f.type === "checkbox" ? false : "")]));
}, { immediate: true });

async function confirm() {
	const missing = props.fields.filter((f) => f.required && !String(values.value[f.name] ?? "").trim());
	if (missing.length) {
		error.value = `Fill in: ${missing.map((f) => f.label).join(", ")}`;
		return;
	}
	busy.value = true;
	error.value = "";
	try {
		await props.submit(values.value);
		open.value = false;
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}
</script>
