<template>
	<!-- How to install by hand in this browser (shared/pwa.js platform), for when the browser
	     hasn't offered its own install dialog: iOS, Safari, private windows, or an older
	     shortcut already installed. -->
	<div>
		<ol class="space-y-2 rounded-4 bg-surface-gray-1 p-3 text-left text-sm text-ink-gray-7">
			<li v-for="(step, i) in steps" :key="i" class="flex gap-2.5">
				<span
					class="flex size-5 shrink-0 items-center justify-center rounded-full bg-[var(--install-brand)] text-2xs font-bold text-white"
					>{{ i + 1 }}</span
				>
				<span class="min-w-0 leading-relaxed">
					<template v-for="(part, j) in step" :key="j">
						<span
							v-if="part.icon"
							class="mx-0.5 inline-flex translate-y-0.5 items-center rounded-1 border border-outline-gray-2 bg-surface-base p-0.5"
							:aria-label="part.label"
							><span :class="[part.icon, 'size-3.5']" aria-hidden="true"
						/></span>
						<strong v-else-if="part.b" class="font-semibold text-ink-gray-9">{{ part.b }}</strong>
						<template v-else>{{ part }}</template>
					</template>
				</span>
			</li>
		</ol>
		<p v-if="privateNote" class="mt-2 flex gap-1.5 text-left text-xs leading-relaxed text-ink-gray-5">
			<span class="lucide-info mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
			<span>
				Don't see the option? Browsers can't install from a private or Incognito window. Use a normal window.
			</span>
		</p>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { pwa } from "./pwa";

const props = defineProps({
	appName: { type: String, default: "the app" },
});

// Chromium browsers (and Android) offer the dialog except in private windows.
const privateNote = computed(() => ["chrome", "edge", "android"].includes(pwa.platform));

// Each step: plain text, { b } for bold, { icon, label } for a browser icon.
const steps = computed(() => {
	switch (pwa.platform) {
		case "ios":
			return [
				["Tap the ", { icon: "lucide-share", label: "Share" }, " ", { b: "Share" }, " button in the browser bar."],
				["Scroll down and tap ", { b: "Add to Home Screen" }, "."],
				["Tap ", { b: "Add" }, "."],
			];
		case "android":
			return [
				["Tap the browser menu ", { icon: "lucide-ellipsis-vertical", label: "Menu" }, " at the top right."],
				["Tap ", { b: "Install app" }, " (or ", { b: "Add to Home screen" }, ")."],
				["Tap ", { b: "Install" }, "."],
			];
		case "mac-safari":
			return [["In the menu bar, choose ", { b: "File" }, " → ", { b: "Add to Dock" }, "."], ["Click ", { b: "Add" }, "."]];
		case "edge":
			return [
				["Click the install icon ", { icon: "lucide-square-plus", label: "Install" }, " in the address bar,"],
				["or open the menu ", { icon: "lucide-ellipsis", label: "Menu" }, " → ", { b: "Apps" }, " → ", { b: `Install ${props.appName}` }, "."],
			];
		default: // Chrome and other Chromium browsers on desktop
			return [
				["Click the install icon ", { icon: "lucide-download", label: "Install" }, " at the right end of the address bar,"],
				["or open the menu ", { icon: "lucide-ellipsis-vertical", label: "Menu" }, " → ", { b: "Cast, save and share" }, " → ", { b: "Install page as app" }, "."],
				["Click ", { b: "Install" }, "."],
			];
	}
});
</script>
