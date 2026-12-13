<template>
	<!-- Change password (My Profile and Settings). The server checks the current password and the
	     System Settings password policy, and signs out the account's other sessions. -->
	<form class="space-y-4" novalidate @submit.prevent="submit">
		<FormControl v-model="current" type="password" label="Current password" autocomplete="current-password" required />
		<div class="grid gap-4 sm:grid-cols-2">
			<div>
				<FormControl v-model="next" type="password" label="New password" autocomplete="new-password" required />
				<div v-if="next" class="mt-2">
					<div class="flex gap-1" aria-hidden="true">
						<span v-for="i in 5" :key="i" class="h-1 flex-1 rounded-full" :class="i <= strength.score ? strength.bar : 'bg-surface-gray-3'" />
					</div>
					<p class="mt-1 text-xs" :class="strength.text">{{ strength.label }}</p>
				</div>
			</div>
			<div>
				<FormControl v-model="confirm" type="password" label="Confirm new password" autocomplete="new-password" required />
				<p v-if="confirm" class="mt-2 flex items-center gap-1 text-xs" :class="matches ? 'text-fp-success' : 'text-fp-danger'">
					<span :class="[matches ? 'lucide-check' : 'lucide-x', 'size-3.5']" aria-hidden="true" />
					{{ matches ? "Passwords match" : "Passwords do not match" }}
				</p>
			</div>
		</div>
		<ErrorMessage :message="error" />
		<div class="flex flex-wrap justify-end gap-2">
			<Button v-if="showClear" label="Clear" @click="clear" />
			<Button variant="solid" class="fp-btn-brand" type="submit" icon-left="lucide-key-round" label="Update password" :loading="saving" :disabled="session.isPreview" />
		</div>
	</form>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, ErrorMessage, FormControl, toast } from "frappe-ui";
import { facultyPortalApi } from "../../services/facultyPortal";
import { errorMessage } from "../../utils/notify";
import { session } from "../../stores/session";

defineProps({ showClear: { type: Boolean, default: false } });
const emit = defineEmits(["done"]);

const current = ref("");
const next = ref("");
const confirm = ref("");
const error = ref("");
const saving = ref(false);
const matches = computed(() => next.value === confirm.value);

// A hint only; the server's password policy decides
const strength = computed(() => {
	const p = next.value;
	const score = [p.length >= 8, p.length >= 12, /[A-Z]/.test(p) && /[a-z]/.test(p), /\d/.test(p), /[^A-Za-z0-9]/.test(p)].filter(Boolean).length;
	const levels = [
		["Very weak", "bg-fp-danger", "text-fp-danger"],
		["Weak", "bg-fp-danger", "text-fp-danger"],
		["Fair", "bg-fp-warning", "text-fp-warning"],
		["Strong", "bg-fp-success", "text-fp-success"],
		["Very strong", "bg-fp-success", "text-fp-success"],
	];
	const [label, bar, text] = levels[Math.max(0, score - 1)];
	return { score: Math.max(1, score), label, bar, text };
});

function clear() {
	current.value = next.value = confirm.value = error.value = "";
}

async function submit() {
	error.value = "";
	if (!current.value) return (error.value = "Enter your current password.");
	if (next.value.length < 8) return (error.value = "The new password must be at least 8 characters.");
	if (!matches.value) return (error.value = "The new passwords do not match.");
	if (next.value === current.value) return (error.value = "The new password must be different from the current one.");
	saving.value = true;
	try {
		await facultyPortalApi.changePassword(current.value, next.value);
		clear();
		toast.success("Password updated. Other devices have been signed out.");
		emit("done");
	} catch (err) {
		error.value = errorMessage(err, "Couldn't update the password. Please try again.");
	} finally {
		saving.value = false;
	}
}
</script>
