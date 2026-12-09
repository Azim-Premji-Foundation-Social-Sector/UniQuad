<template>
	<Dialog v-model:open="open" size="lg" title="Add Guardian" icon="lucide-user-plus">
		<form id="sp-add-guardian" class="grid grid-cols-1 gap-3 sm:grid-cols-2" novalidate @submit.prevent="save">
			<FormControl v-model="form.first_name" label="First Name" required autocomplete="off" maxlength="70" />
			<FormControl v-model="form.last_name" label="Last Name" autocomplete="off" maxlength="70" />
			<FormControl v-model="form.relation" type="select" label="Relation" required :options="relationOptions" />
			<FormControl v-model="form.phone" type="tel" label="Phone" inputmode="tel" autocomplete="off" maxlength="20" />
			<FormControl v-model="form.email" type="email" label="Email" inputmode="email" autocapitalize="none" autocomplete="off" maxlength="140" />
			<FormControl v-model="form.occupation" label="Occupation" autocomplete="off" maxlength="140" />
		</form>
		<p class="mt-3 text-p-sm text-ink-gray-5">The administration office is told about every guardian you add. To change or remove one, please contact the office.</p>
		<ErrorMessage class="mt-2" :message="error" />
		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button type="submit" form="sp-add-guardian" variant="solid" class="sp-btn-brand" label="Save Guardian" :loading="busy" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Dialog, ErrorMessage, FormControl } from "frappe-ui";
import { homeApi } from "../../services/home";
import { errorMessage, notify } from "../../utils/notify";

const props = defineProps({
	relations: { type: Array, default: () => [] },
});
const emit = defineEmits(["added"]);
const open = defineModel("open", { type: Boolean, default: false });

const blank = () => ({ first_name: "", last_name: "", relation: "", phone: "", email: "", occupation: "" });
const form = reactive(blank());
const error = ref("");
const busy = ref(false);
const relationOptions = computed(() => [{ label: "Select", value: "" }, ...props.relations.map((r) => ({ label: r, value: r }))]);

watch(open, (v) => {
	if (v) {
		Object.assign(form, blank());
		error.value = "";
	}
});

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PHONE_RE = /^\+?[0-9][0-9 -]{5,18}[0-9]$/;

async function save() {
	error.value = "";
	const v = Object.fromEntries(Object.entries(form).map(([k, x]) => [k, String(x || "").trim()]));
	if (!v.first_name || !v.relation) return (error.value = "First Name and Relation are required");
	if (v.phone && !PHONE_RE.test(v.phone)) return (error.value = "Please enter a valid phone number.");
	if (v.email && !EMAIL_RE.test(v.email)) return (error.value = "Please enter a valid email address.");
	busy.value = true;
	try {
		const r = await homeApi.addGuardian(v);
		open.value = false;
		notify.success("Guardian added successfully");
		emit("added", r?.guardians || null);
	} catch (err) {
		error.value = errorMessage(err, "Failed to add guardian");
	} finally {
		busy.value = false;
	}
}
</script>
