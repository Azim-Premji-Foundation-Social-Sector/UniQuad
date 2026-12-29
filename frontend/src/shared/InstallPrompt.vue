<template>
	<!-- "Install the Parent / Faculty Portal" popup (shared/pwa.js), as in the Pathways app. Shown shortly after
	     the page opens until the app is installed. Install opens the browser's own install dialog
	     when the browser offers one, otherwise it expands the steps for this browser (a web page
	     cannot start an install by itself, e.g. on iOS). "Not now" hides it for this visit.
	     A card bottom-right on desktop, a bottom sheet on phones; below dialogs. -->
	<Transition
		enter-from-class="translate-y-4 opacity-0"
		enter-active-class="transition duration-300 ease-out"
		leave-to-class="translate-y-4 opacity-0"
		leave-active-class="transition duration-200 ease-in"
	>
		<div
			v-if="visible"
			role="dialog"
			aria-labelledby="pwa-install-title"
			class="fixed inset-x-3 z-[48] rounded-6 border border-outline-gray-2 bg-surface-elevation-2 p-4 text-ink-gray-8 shadow-2xl sm:inset-x-auto sm:right-5 sm:w-[24rem]"
			:style="{ bottom: `calc(${bottomOffset} + env(safe-area-inset-bottom))`, '--install-brand': brand }"
		>
			<div class="flex items-start gap-3">
				<img :src="icon" alt="" class="size-11 shrink-0 rounded-5" />
				<div class="min-w-0 flex-1">
					<h2 id="pwa-install-title" class="text-base-semibold text-ink-gray-9">Install {{ appName }}</h2>
					<p class="mt-1 text-p-sm text-ink-gray-6">
						Open it from your {{ onPhone ? "home screen" : "desktop or taskbar" }} in its own window: {{ blurb }}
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

			<!-- No install dialog from the browser (yet): how to do it by hand. -->
			<InstallSteps v-if="!pwa.canInstall && showSteps" class="mt-3" :app-name="appName" />

			<div class="mt-4 flex justify-end gap-2">
				<Button variant="ghost" label="Not now" @click="notNow" />
				<Button
					v-if="pwa.canInstall || !showSteps"
					variant="solid"
					class="install-brand-button"
					icon-left="lucide-download"
					label="Install"
					@click="install"
				/>
				<Button v-else variant="solid" class="install-brand-button" label="Got it" @click="notNow" />
			</div>
		</div>
	</Transition>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { Button } from "frappe-ui";
import InstallSteps from "./InstallSteps.vue";
import { dismissInstall, initPWA, installAvailable, promptInstall, pwa, recentlyDismissed } from "./pwa";

const props = defineProps({
	appName: { type: String, default: "Parent Portal" },
	icon: { type: String, default: "/assets/slcm/pwa/parent/icon-192.png" },
	// What the app gives, after "in its own window: "
	blurb: { type: String, default: "attendance, grades and fees in one tap." },
	// Brand colour for the buttons and step numbers
	brand: { type: String, default: "#920c24" },
	// Room to leave below the popup (e.g. a phone bottom navigation bar)
	bottomOffset: { type: String, default: "0.75rem" },
	// The page may hold the popup back (e.g. while a dialog is open)
	enabled: { type: Boolean, default: true },
});

initPWA();

// A short beat so the page paints first and Chrome's install event (which usually arrives
// within it) can turn the steps into a one-click Install.
const ready = ref(false);
const closed = ref(recentlyDismissed());
// The manual steps, shown when Install is pressed without a browser dialog.
const showSteps = ref(false);
let timer = null;
onMounted(() => (timer = setTimeout(() => (ready.value = true), 900)));
onBeforeUnmount(() => clearTimeout(timer));

// The menu's "Install app" reopens it after "Not now".
watch(
	() => pwa.forceOpen,
	(open) => {
		if (open) {
			closed.value = false;
			ready.value = true;
			showSteps.value = true; // asked for it from the menu: go straight to how
		}
	},
);

const visible = computed(() => props.enabled && ready.value && !closed.value && installAvailable());
watch(visible, (open) => (pwa.promptOpen = open), { immediate: true });
onBeforeUnmount(() => (pwa.promptOpen = false));
const onPhone = computed(() => pwa.platform === "ios" || pwa.platform === "android");

function notNow() {
	closed.value = true;
	dismissInstall();
}

async function install() {
	// No dialog from the browser: explain how instead.
	if (!pwa.canInstall) {
		showSteps.value = true;
		return;
	}
	closed.value = true;
	const accepted = await promptInstall();
	// Cancelled in the browser's dialog: treat it as "not now".
	if (!accepted) dismissInstall();
}
</script>
