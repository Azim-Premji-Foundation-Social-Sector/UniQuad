<template>
	<!-- Step 1 asks only the admit card; the server says what comes next: password (a password is
	     set) or first (first visit: a link to set the password is mailed to the email registered
	     with CLAT). Also forgot / reset (the mailed link opens the reset step). -->
	<div class="mx-auto max-w-md">
		<SectionCard :title="copy.title" :description="copy.sub">
			<Alert
				v-if="auth.message"
				class="mb-4"
				:theme="auth.ok ? 'green' : 'red'"
				v-bind="alertText"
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
				<template v-if="mode === 'reset'">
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
				<FormControl v-if="['password', 'reset'].includes(mode)" v-model="show" type="checkbox" label="Show password" />

				<Button
					type="submit"
					variant="solid"
					size="md"
					class="w-full"
					:label="mode === 'first' && sent ? (wait ? `Send again in ${wait}s` : 'Send the link again') : copy.button"
					:disabled="mode === 'first' && wait > 0"
					:loading="busy"
				/>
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
import { computed, onBeforeUnmount, ref } from "vue";
import { authApi, boot, portal, showAuth, signedIn } from "../../stores/portal";
import { router } from "../../router";
import { errorMessage, notify } from "../../../shared/clat/notify";
import SectionCard from "../common/SectionCard.vue";

const auth = portal.auth;
const mode = computed(() => auth.mode);
const admit = ref(auth.admit);
const password = ref("");
const newPassword = ref("");
const confirm = ref("");
const show = ref(false);
const busy = ref(false);
// first visit: the link was sent; "Send again" after a short wait (the server sends one per 2 minutes)
const sent = ref(false);
const wait = ref(0);
let timer = null;
function startWait(seconds) {
	clearInterval(timer);
	wait.value = seconds;
	timer = setInterval(() => {
		wait.value -= 1;
		if (wait.value <= 0) clearInterval(timer);
	}, 1000);
}
onBeforeUnmount(() => clearInterval(timer));

const COPY = {
	admit: ["Candidate login", "Enter your CLAT Admit Card Number to continue.", "Continue"],
	password: ["Welcome back", "Enter the password you set for the CLAT Admission portal.", "Log in"],
	first: ["Set up your login", "This is your first visit. We will email a link to set your password to the email address registered with CLAT.", "Email me the link"],
	forgot: ["Forgot password", "We will send a link to set a new password to the email registered with CLAT.", "Send reset link"],
	reset: ["Set your password", "Choose a password for the CLAT Admission portal. You will log in with your Admit Card Number and this password.", "Set password and continue"],
};
const copy = computed(() => {
	const [title, sub, button] = COPY[mode.value];
	return { title, sub, button };
});

// frappe-ui's Alert keeps its title on one line (cut short); a longer message goes in the description,
// which wraps (the "we have sent a link" reply, the lockout message)
const alertText = computed(() =>
	auth.message.length <= 60
		? { title: auth.message }
		: { title: auth.ok ? "Check your email" : "Please check", description: auth.message },
);

function go(next, message = "", ok = false) {
	password.value = newPassword.value = confirm.value = "";
	sent.value = false;
	clearInterval(timer);
	wait.value = 0;
	showAuth(next, message, ok);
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
	if (m === "reset") {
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
		if (m === "first") {
			showAuth(m, await authApi.requestFirstLink(auth.admit), true);
			sent.value = true;
			startWait(120);
			return;
		}
		const r = m === "password" ? await authApi.login(auth.admit, password.value)
			: await authApi.resetPassword(portal.resetToken, newPassword.value);
		portal.resetToken = "";
		if (await signedIn(r.token)) {
			router.push({ name: "form" });
			notify.info("We put back what you had typed. Click Save draft to keep it.");
		}
	} catch (err) {
		const message = errorMessage(err);
		showAuth(m, message);
	} finally {
		busy.value = false;
	}
}
</script>
