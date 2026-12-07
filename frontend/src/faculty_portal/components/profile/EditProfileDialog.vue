<template>
	<!-- Edit the fields a faculty member may change themselves, or their password -->
	<Dialog :open="open" title="Edit profile" size="2xl" @update:open="$emit('update:open', $event)">
		<TabButtons v-model="tab" class="mb-5" :options="[{ value: 'info', label: 'Profile info', icon: 'lucide-user-pen' }, { value: 'password', label: 'Change password', icon: 'lucide-key-round' }]" />
		<form v-if="tab === 'info'" id="fp-edit-profile" class="space-y-4" novalidate @submit.prevent="save">
			<div class="grid gap-4 sm:grid-cols-2">
				<FormControl v-model="form.phone" type="tel" label="Phone" autocomplete="tel" />
				<FormControl v-model="form.experience_years" type="number" label="Years of experience" :min="0" :max="80" />
				<FormControl v-model="form.qualification" label="Highest qualification" />
				<FormControl v-model="form.specialization" label="Specialization" />
			</div>
			<FormControl v-model="form.institution" label="Institution" />
			<FormControl v-model="form.highlights" type="textarea" label="Highlights / bio" :rows="4" />
			<p class="text-xs text-ink-gray-5">Name, email, department, designation and joining date can only be changed by an administrator.</p>
			<ErrorMessage :message="error" />
		</form>
		<PasswordForm v-else @done="$emit('update:open', false)" />
		<template v-if="tab === 'info'" #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="$emit('update:open', false)" />
				<Button variant="solid" class="fp-btn-brand" type="submit" form="fp-edit-profile" icon-left="lucide-save" label="Save" :loading="saving" :disabled="session.isPreview" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { reactive, ref, watch } from "vue";
import { Button, Dialog, ErrorMessage, FormControl, TabButtons, toast } from "frappe-ui";
import PasswordForm from "./PasswordForm.vue";
import { facultyPortalApi } from "../../services/facultyPortal";
import { errorMessage } from "../../utils/notify";
import { session } from "../../stores/session";

const props = defineProps({
	open: { type: Boolean, default: false },
	faculty: { type: Object, default: null }, // get_profile().faculty
	startTab: { type: String, default: "info" },
});
const emit = defineEmits(["update:open", "saved"]);

const tab = ref("info");
const form = reactive({ phone: "", experience_years: "", qualification: "", specialization: "", institution: "", highlights: "" });
const error = ref("");
const saving = ref(false);

watch(
	() => props.open,
	(isOpen) => {
		if (!isOpen) return;
		tab.value = props.startTab;
		error.value = "";
		const f = props.faculty || {};
		Object.assign(form, {
			phone: f.phone || "",
			experience_years: f.experience_years ?? "",
			qualification: f.qualification || "",
			specialization: f.specialization || "",
			institution: f.institution || "",
			highlights: f.highlights || "",
		});
	},
);

async function save() {
	error.value = "";
	const years = String(form.experience_years ?? "").trim();
	if (years && !(Number(years) >= 0 && Number(years) <= 80)) return (error.value = "Years of experience must be between 0 and 80.");
	saving.value = true;
	try {
		await facultyPortalApi.updateProfile({ ...form, experience_years: years });
		toast.success("Profile updated");
		emit("update:open", false);
		emit("saved");
	} catch (err) {
		error.value = errorMessage(err, "Couldn't save your profile. Please try again.");
	} finally {
		saving.value = false;
	}
}
</script>
