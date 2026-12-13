<template>
	<!-- Step 1 asks only the admit card; the server says what comes next: password (a password is
	     set) or first (first visit: date of birth + a new password). Also forgot / reset. -->
	<div class="mx-auto max-w-md">
		<SectionCard :title="copy.title" :description="copy.sub">
			<Alert
				v-if="auth.message"
				class="mb-4"
				:theme="auth.ok ? 'green' : 'red'"
				:title="auth.message"
				role="alert"
			/>
			<form class="space-y-4" @submit.prevent="submit">
				<FormControl
					v-if="mode === 'admit' || mode === 'forgot'"
					v-model="admit"
					label="CLAT Admit Card Number"
					autocomplete="username"
					inputmode="numeric"
					maxlength="30"
					required
				/>
				<div v-else-if="mode !== 'reset'" class="flex items-center justify-between rounded-4 bg-surface-gray-1 px-3 py-2">
					<div>
						<div class="text-xs text-ink-gray-5">CLAT Admit Card Number</div>
						<div class="text-base-semibold tabular-nums text-ink-gray-9">{{ auth.admit }}</div>
					</div>
					<Button variant="ghost" label="Change" @click="go('admit')" />
				</div>

				<FormControl
					v-if="mode === 'password'"
					v-model="password"
					:type="show ? 'text' : 'password'"
					label="Password"
					autocomplete="current-password"
					maxlength="128"
					required
				/>
				<DobSelect v-if="mode === 'first'" v-model="dob" />
				<template v-if="mode === 'first' || mode === 'reset'">
					<FormControl
						v-model="newPassword"
						:type="show ? 'text' : 'password'"
						label="New password"
						description="At least 8 characters, with letters and numbers."
						autocomplete="new-password"
						maxlength="128"
						required
					/>
					<FormControl v-model="confirm" :type="show ? 'text' : 'password'" label="Confirm new password" autocomplete="new-password" maxlength="128" required />
				</template>
				<FormControl v-if="['password', 'first', 'reset'].includes(mode)" v-model="show" type="checkbox" label="Show password" />

				<Button type="submit" variant="solid" size="md" class="w-full" :label="copy.button" :loading="busy" />
			</form>
			<div class="mt-3 flex justify-end">
				<Button v-if="mode === 'password'" variant="ghost" label="Forgot password?" @click="go('forgot')" />
				<Button v-if="mode === 'forgot'" variant="ghost" label="Back to log in" @click="go('admit')" />
			</div>
			<p class="mt-4 border-t border-outline-gray-1 pt-3 text-p-sm text-ink-gray-5">
				Use the email registered with CLAT for all messages. Need help? Write to the Admissions Office<template v-if="boot.admissions_email">
					at <a class="text-ink-blue-link" :href="`mailto:${boot.admissions_email}`">{{ boot.admissions_email }}</a></template>.
			</p>
		</SectionCard>
	</div>
</template>

<script setup>
import { Alert, Button, FormControl } from "frappe-ui";
import { computed, reactive, ref } from "vue";
import { authApi, boot, portal, showAuth, signedIn } from "../../stores/portal";
import { router } from "../../router";
import { errorMessage, notify } from "../../../shared/clat/notify";
import SectionCard from "../common/SectionCard.vue";
import DobSelect from "./DobSelect.vue";

const auth = portal.auth;
const mode = computed(() => auth.mode);
const admit = ref(auth.admit);
const password = ref("");
const newPassword = ref("");
const confirm = ref("");
const show = ref(false);
const dob = reactive({ d: "", m: "", y: "" });
const busy = ref(false);

const COPY = {
	admit: ["Candidate login", "Enter your CLAT Admit Card Number to continue.", "Continue"],
	password: ["Welcome back", "Enter the password you set for the CLAT Admission portal.", "Log in"],
	first: ["Set up your login", "This is your first visit. Confirm the date of birth in your CLAT application, then choose a password for next time.", "Set password and continue"],
	forgot: ["Forgot password", "We will send a link to set a new password to the email registered with CLAT.", "Send reset link"],
	reset: ["Set a new password", "Choose a new password for the CLAT Admission portal.", "Set new password"],
};
const copy = computed(() => {
	const [title, sub, button] = COPY[mode.value];
	return { title, sub, button };
});

function go(next, message = "", ok = false) {
	password.value = newPassword.value = confirm.value = "";
	showAuth(next, message, ok);
}

function dobValue() {
	if (!dob.d || !dob.m || !dob.y) return "";
	const iso = `${dob.y}-${dob.m}-${dob.d}`;
	// 31 February etc.: the Date object rolls over to another month
	return new Date(`${iso}T00:00:00`).getMonth() + 1 === Number(dob.m) ? iso : null;
}
function passwordProblem() {
	if (newPassword.value !== confirm.value) return "The two passwords do not match.";
	const p = newPassword.value;
	if (p.length < 8 || !/[A-Za-z]/.test(p) || !/[0-9]/.test(p)) return "Use at least 8 characters, with letters and numbers.";
	return "";
}

async function submit() {
	auth.message = "";
	const m = mode.value;
	let date = "";
	if (m === "first") {
		date = dobValue();
		if (!date) return showAuth(m, date === "" ? "Please select your date of birth." : "That date does not exist. Please check the day and month.");
	}
	if (m === "first" || m === "reset") {
		const problem = passwordProblem();
		if (problem) return showAuth(m, problem);
	}
	busy.value = true;
	try {
		if (m === "admit" || m === "forgot") auth.admit = String(admit.value || "").trim();
		if (m === "admit") {
			const r = await authApi.checkAdmitCard(auth.admit);
			return go(r.next === "password" ? "password" : "first");
		}
		if (m === "forgot") return go("admit", await authApi.requestReset(auth.admit), true);
		const r = m === "password" ? await authApi.login(auth.admit, password.value)
			: m === "first" ? await authApi.firstLogin(auth.admit, date, newPassword.value)
			: await authApi.resetPassword(portal.resetToken, newPassword.value);
		portal.resetToken = "";
		if (await signedIn(r.token)) {
			router.push({ name: "form" });
			notify.info("We put back what you had typed. Click Save draft to keep it.");
		}
	} catch (err) {
		const message = errorMessage(err);
		// a password was set meanwhile (e.g. in another tab): ask for it instead
		showAuth(m === "first" && /already set a password/.test(message) ? "password" : m, message);
	} finally {
		busy.value = false;
	}
}
</script>
