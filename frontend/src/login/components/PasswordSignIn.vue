<template>
	<!-- Step 1: email/username + password -->
	<form v-if="step === 'credentials'" class="space-y-4" novalidate @submit.prevent="submitCredentials">
		<TextInput
			v-model="usr"
			size="md"
			label="Email or username"
			placeholder="you@example.com"
			autocomplete="username"
			:disabled="busy"
			:error="errors.usr"
			@update:model-value="errors.usr = ''"
		/>
		<Password
			v-model="pwd"
			size="md"
			label="Password"
			placeholder="Your password"
			autocomplete="current-password"
			:disabled="busy"
			:error="errors.pwd"
			@update:model-value="errors.pwd = ''"
		/>
		<div class="flex items-center justify-end text-sm">
			<button
				type="button"
				class="login-link text-[var(--login-brand)] hover:underline"
				:disabled="busy"
				@click="go('forgot')"
			>
				Forgot password?
			</button>
		</div>
		<div aria-live="polite">
			<Alert
				v-if="activeAlert"
				:theme="activeAlert.theme"
				:title="activeAlert.title"
				:description="activeAlert.text"
				:role="activeAlert.theme === 'red' ? 'alert' : 'status'"
				:dismissible="activeAlert.theme !== 'green'"
				@dismiss="clearMessages"
			/>
		</div>
		<Button
			type="submit"
			class="login-brand-button w-full"
			size="md"
			variant="solid"
			label="Sign in"
			loading-text="Signing in…"
			:loading="busy"
		/>
	</form>

	<!-- Step 2: two-factor code -->
	<form v-else-if="step === 'otp'" class="space-y-4" novalidate @submit.prevent="submitCode">
		<p class="text-p-sm text-ink-gray-6">{{ otpPrompt }}</p>
		<TextInput
			ref="otpInput"
			v-model="otp"
			size="md"
			label="Verification code"
			placeholder="6-digit code"
			autocomplete="one-time-code"
			inputmode="numeric"
			maxlength="10"
			:disabled="busy"
			:error="errors.otp"
			@update:model-value="onOtpInput"
		/>
		<div aria-live="polite">
			<Alert
				v-if="activeAlert"
				:theme="activeAlert.theme"
				:title="activeAlert.title"
				:description="activeAlert.text"
				:role="activeAlert.theme === 'red' ? 'alert' : 'status'"
				:dismissible="activeAlert.theme !== 'green'"
				@dismiss="clearMessages"
			/>
		</div>
		<Button
			type="submit"
			class="login-brand-button w-full"
			size="md"
			variant="solid"
			label="Verify"
			loading-text="Verifying…"
			:loading="busy"
		/>
		<BackLink label="Back to sign in" :disabled="busy" @click="go('credentials')" />
	</form>

	<!-- Forgot password -->
	<form v-else class="space-y-4" novalidate @submit.prevent="submitEmail">
		<p class="text-p-sm text-ink-gray-6">
			Enter the email address of your account. We'll send a link to set a new password.
		</p>
		<TextInput
			ref="emailInput"
			v-model="email"
			size="md"
			type="email"
			label="Email address"
			placeholder="you@example.com"
			autocomplete="email"
			:disabled="busy"
			:error="errors.email"
			@update:model-value="errors.email = ''"
		/>
		<div aria-live="polite">
			<Alert
				v-if="activeAlert"
				:theme="activeAlert.theme"
				:title="activeAlert.title"
				:description="activeAlert.text"
				:role="activeAlert.theme === 'red' ? 'alert' : 'status'"
				:dismissible="activeAlert.theme !== 'green'"
				@dismiss="clearMessages"
			/>
		</div>
		<Button
			type="submit"
			class="login-brand-button w-full"
			size="md"
			variant="solid"
			label="Send reset link"
			loading-text="Sending…"
			:loading="busy"
		/>
		<BackLink label="Back to sign in" :disabled="busy" @click="go('credentials')" />
	</form>
</template>

<script setup>
import { computed, h, nextTick, reactive, ref, watch } from "vue";
import { Alert, Button, Password, TextInput } from "frappe-ui";
import { finishSignIn, requestPasswordReset, signIn, verifyCode } from "../api";

const props = defineProps({
	tab: { type: String, required: true },
	redirectTo: { type: String, default: "" },
	externalError: { type: String, default: "" },
});
const emit = defineEmits(["wrong-tab", "clear-external-error", "message-change"]);

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const step = ref("credentials"); // credentials | otp | forgot
const usr = ref("");
const pwd = ref("");
const otp = ref("");
const email = ref("");
const tmpId = ref(null);
const otpPrompt = ref("");
const busy = ref(false);
const otpInput = ref(null);
const emailInput = ref(null);
const errors = reactive({ usr: "", pwd: "", otp: "", email: "" });
const message = ref(null); // { theme, title, text }

const activeAlert = computed(() => {
	if (message.value) return message.value;
	if (props.externalError) {
		return { theme: "red", title: "Couldn't sign you in", text: props.externalError };
	}
	return null;
});

watch(activeAlert, (val) => emit("message-change", Boolean(val)), { immediate: true });

function clearMessages() {
	message.value = null;
	emit("clear-external-error");
}

function clearMessage() {
	message.value = null;
	Object.keys(errors).forEach((k) => (errors[k] = ""));
}

defineExpose({ clearMessage });

const BackLink = (p, { emit }) =>
	h(
		"button",
		{
			type: "button",
			disabled: p.disabled,
			class: "login-link block w-full text-center text-sm text-[var(--login-brand)] hover:underline disabled:opacity-50",
			onClick: () => emit("click"),
		},
		p.label,
	);
BackLink.props = ["label", "disabled"];
BackLink.emits = ["click"];

function onOtpInput(value) {
	otp.value = String(value).replace(/\D/g, "");
	errors.otp = "";
}

async function go(next) {
	step.value = next;
	clearMessages();
	Object.keys(errors).forEach((k) => (errors[k] = ""));
	if (next === "credentials") {
		otp.value = "";
		tmpId.value = null;
	} else if (next === "forgot" && !email.value && EMAIL.test(usr.value.trim())) {
		email.value = usr.value.trim();
	}
	await nextTick();
	if (next === "otp") otpInput.value?.focus?.();
	else if (next === "forgot") emailInput.value?.focus?.();
}

async function run(task) {
	busy.value = true;
	clearMessages();
	try {
		await task();
	} catch (e) {
		// Wrong tab for this account: the page switches tabs and shows the message there.
		if (e.tab && e.tab !== props.tab) {
			busy.value = false;
			emit("wrong-tab", { tab: e.tab, message: e.message });
			return;
		}
		const title = step.value === "credentials" || step.value === "otp" ? "Couldn't sign you in" : "Couldn't send the email";
		message.value = { theme: "red", title, text: e.message };
		busy.value = false;
	}
}

function submitCredentials() {
	clearMessages();
	errors.usr = usr.value.trim() ? "" : "Please enter your email or username.";
	errors.pwd = pwd.value ? "" : "Please enter your password.";
	if (errors.usr || errors.pwd) return;

	run(async () => {
		const result = await signIn(usr.value.trim(), pwd.value, props.tab);
		if (result.verify) {
			tmpId.value = result.verify.tmpId;
			otpPrompt.value = result.verify.prompt;
			step.value = "otp";
			busy.value = false;
			await nextTick();
			otpInput.value?.focus?.();
		} else if (result.done) {
			signedIn();
		}
	});
}

function submitCode() {
	clearMessages();
	errors.otp = otp.value ? "" : "Please enter the verification code.";
	if (errors.otp) return;
	run(async () => {
		await verifyCode(tmpId.value, otp.value, props.tab);
		signedIn();
	});
}

function submitEmail() {
	clearMessages();
	const value = email.value.trim();
	errors.email = !value
		? "Please enter your email address."
		: EMAIL.test(value)
			? ""
			: "That doesn't look like an email address. Please check it.";
	if (errors.email) return;

	run(async () => {
		const text = await requestPasswordReset(value);
		message.value = { theme: "green", title: "Check your email", text };
		busy.value = false;
	});
}

function signedIn() {
	message.value = { theme: "green", title: "Signed in", text: "Taking you to your page…" };
	finishSignIn(props.tab, props.redirectTo);
}
</script>
