<template>
	<!-- "Turn on notifications" card. Push is on by default (push.js), but a browser only sends
	     notifications after the person allows them once, and only from a tap. So while the browser
	     hasn't been asked yet, this card offers that one tap. Not shown when the user turned push
	     off on this device, when the browser blocks notifications, where push can't work (iPhone
	     outside the Home Screen app, plain http) or when the institution switched push off.
	     "Not now" hides it for this visit. Waits while the install popup is open (same corner). -->
	<Transition
		enter-from-class="translate-y-4 opacity-0"
		enter-active-class="transition duration-300 ease-out"
		leave-to-class="translate-y-4 opacity-0"
		leave-active-class="transition duration-200 ease-in"
	>
		<div
			v-if="visible"
			role="dialog"
			aria-labelledby="push-prompt-title"
			class="fixed inset-x-3 z-[47] rounded-6 border border-outline-gray-2 bg-surface-elevation-2 p-4 text-ink-gray-8 shadow-2xl sm:inset-x-auto sm:right-5 sm:w-[24rem]"
			:style="{ bottom: `calc(${bottomOffset} + env(safe-area-inset-bottom))`, '--install-brand': brand }"
		>
			<div class="flex items-start gap-3">
				<span
					class="flex size-11 shrink-0 items-center justify-center rounded-5 bg-[var(--install-brand)] text-white"
					aria-hidden="true"
				>
					<span class="lucide-bell-ring size-5" />
				</span>
				<div class="min-w-0 flex-1">
					<h2 id="push-prompt-title" class="text-base-semibold text-ink-gray-9">Turn on notifications</h2>
					<p class="mt-1 text-p-sm text-ink-gray-6">
						Get alerts from the {{ appName }} on this device, even when it's closed: {{ blurb }}
					</p>
				</div>
				<button
					type="button"
					class="-mr-1 -mt-1 shrink-0 rounded-3 p-1 text-ink-gray-5 hover:bg-surface-gray-2"
					aria-label="Close"
					@click="notNow"
				>
					<span class="lucide-x size-4" aria-hidden="true" />
				</button>
			</div>
			<p v-if="error" class="mt-3 text-p-sm text-ink-red-4" role="status">{{ error }}</p>
			<div class="mt-4 flex justify-end gap-2">
				<Button variant="ghost" label="Not now" @click="notNow" />
				<Button
					variant="solid"
					class="install-brand-button"
					icon-left="lucide-bell"
					label="Turn on"
					:loading="working"
					@click="turnOn"
				/>
			</div>
		</div>
	</Transition>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { Button } from "frappe-ui";
import { notificationsApi } from "./api";
import { permission, pushOptedOut, pushSubscribe, pushSupport } from "./push";
import { pwa } from "../pwa";

const props = defineProps({
	portal: { type: String, required: true },
	user: { type: String, default: "" },
	appName: { type: String, default: "portal" },
	// What the alerts are about, after "even when it's closed: "
	blurb: { type: String, default: "announcements, reminders and updates." },
	brand: { type: String, default: "#920c24" },
	bottomOffset: { type: String, default: "0.75rem" },
	// The page may hold the card back (admin preview, View as)
	enabled: { type: Boolean, default: true },
});

const dismissKey = `slcm-${props.portal}-push-prompt-dismissed`;
const eligible = ref(false);
const closed = ref(sessionHas(dismissKey));
const working = ref(false);
const error = ref("");
let timer = null;

// Asked only while the browser hasn't decided: "granted" subscribes by itself (pushSync),
// "denied" can only be changed in the browser's settings (the Settings page shows how).
function askable() {
	return pushSupport() === "ok" && permission() === "default" && !pushOptedOut(props.portal, props.user);
}

onMounted(() => {
	if (!props.enabled || closed.value || !askable()) return;
	// After the page and the install popup's own beat (InstallPrompt waits 0.9 s)
	timer = setTimeout(async () => {
		try {
			const config = await notificationsApi(props.portal).pushConfig();
			eligible.value = !!(config.enabled && config.public_key) && askable();
		} catch {
			eligible.value = false;
		}
	}, 2500);
});
onBeforeUnmount(() => clearTimeout(timer));

const visible = computed(() => props.enabled && eligible.value && !closed.value && !pwa.promptOpen);

function notNow() {
	closed.value = true;
	sessionSet(dismissKey);
}

async function turnOn() {
	// No await before pushSubscribe: the browser's permission prompt must come from this tap
	working.value = true;
	error.value = "";
	try {
		const result = await pushSubscribe(props.portal, props.user);
		if (result === "dismissed") sessionSet(dismissKey);
		closed.value = true; // on, or blocked (the Settings page explains how to unblock)
	} catch (e) {
		error.value = e.message || "Couldn't turn on notifications. Please try again.";
	} finally {
		working.value = false;
	}
}

function sessionHas(key) {
	try {
		return sessionStorage.getItem(key) === "1";
	} catch {
		return false;
	}
}
function sessionSet(key) {
	try {
		sessionStorage.setItem(key, "1");
	} catch {
		/* storage blocked */
	}
}
</script>
