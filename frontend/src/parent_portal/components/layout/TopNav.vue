<template>
	<!-- Top navbar: brand (Parent Portal Settings > Branding), dark mode, attendance alerts, account -->
	<header class="pp-nav fixed inset-x-0 top-0 z-30 flex items-center justify-between gap-3 px-3 sm:px-5">
		<div class="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
			<button
				type="button"
				class="flex size-10 shrink-0 items-center justify-center rounded-4 text-pp-nav-text hover:bg-pp-accent-soft md:hidden"
				aria-label="Open menu"
				:aria-expanded="menuOpen"
				aria-controls="pp-sidebar"
				@click="$emit('toggle-menu')"
			>
				<span class="lucide-menu size-5" aria-hidden="true" />
			</button>
			<RouterLink :to="homeLink" class="flex min-w-0 items-center gap-2.5 text-pp-nav-text">
				<span v-if="settings.show_logo" class="flex size-9 shrink-0 items-center justify-center overflow-hidden rounded-5">
					<img v-if="settings.logo && !logoFailed" :src="settings.logo" alt="" class="size-8 object-contain" @error="logoFailed = true" />
					<span v-else class="text-lg-bold" aria-hidden="true">{{ (title || "P")[0] }}</span>
				</span>
				<span class="flex min-w-0 flex-col">
					<span class="truncate text-base-bold leading-tight sm:text-md-bold">{{ brandText }}</span>
					<span class="truncate text-2xs text-ink-gray-6">{{ settings.portal_subtitle || "Parent Portal" }}</span>
				</span>
			</RouterLink>
		</div>

		<div class="flex shrink-0 items-center gap-1.5 sm:gap-2">
			<span class="hidden rounded-full border border-pp-accent-mid bg-pp-accent-soft px-2.5 py-0.5 text-xs text-pp-accent lg:inline">
				Parent Portal
			</span>
			<button
				type="button"
				class="flex size-9 items-center justify-center rounded-4 text-pp-nav-text hover:bg-pp-accent-soft"
				:aria-label="isDark ? 'Switch to light mode' : 'Switch to dark mode'"
				:title="isDark ? 'Light mode' : 'Dark mode'"
				@click="toggleDark"
			>
				<span :class="[isDark ? 'lucide-sun' : 'lucide-moon', 'size-5']" aria-hidden="true" />
			</button>
			<NotificationBell
				portal="parent"
				:attention="attention"
				:centre-route="{ name: 'notifications', query: { ward: session.activeWard } }"
				:settings-route="{ name: 'notification-settings', query: { ward: session.activeWard } }"
				trigger-class="border border-pp-accent-mid bg-pp-accent-soft text-pp-accent hover:bg-pp-accent-mid"
			/>
			<Dropdown :options="accountOptions" side="bottom" align="end">
				<button
					type="button"
					class="flex size-9 items-center justify-center rounded-full border-2 border-white/60 bg-pp-secondary text-base-bold text-white shadow-sm"
					:aria-label="`Account menu for ${session.user.full_name}`"
				>
					{{ session.user.initial }}
				</button>
			</Dropdown>
		</div>
	</header>
</template>

<script setup>
import { computed, ref } from "vue";
import { Dropdown } from "frappe-ui";
import NotificationBell from "../../../shared/notifications/NotificationBell.vue";
import { session } from "../../stores/session";
import { confirmSignOut } from "../../composables/useSignOut";
import { installAvailable, openInstallGuide } from "../../../shared/pwa";
import { percent } from "../../utils/format";

defineProps({ menuOpen: { type: Boolean, default: false } });
defineEmits(["toggle-menu"]);

const settings = computed(() => session.settings);
const title = computed(() => settings.value.portal_title || "Parent Portal");
const brandText = computed(() => settings.value.nav_brand_text || title.value);
const homeLink = computed(() => ({ name: "dashboard", query: { ward: session.activeWard } }));

// "Needs attention" in the bell: the ward's courses below the attendance threshold (live data)
const attention = computed(() =>
	(session.alerts.attendance || []).map((a) => ({
		title: a.course_name,
		subtitle: `${percent(a.pct)} · needs ${Math.round(session.alerts.threshold)}% to be eligible`,
		icon: "lucide-calendar-x",
		tone: "danger",
		to: { name: "attendance", query: { ward: session.activeWard } },
	})),
);
const logoFailed = ref(false);

// Dark mode: frappe-ui reads data-theme on <html>; "pp-dark" is the old portal's preference key
const isDark = ref(document.documentElement.getAttribute("data-theme") === "dark");
function toggleDark() {
	isDark.value = !isDark.value;
	document.documentElement.setAttribute("data-theme", isDark.value ? "dark" : "light");
	try {
		localStorage.setItem("pp-dark", isDark.value ? "1" : "0");
	} catch {
		// storage blocked: the choice lasts for this page only
	}
}

const accountOptions = computed(() => [
	{
		group: "account",
		hideLabel: true,
		options: [
			{ label: session.user.full_name || session.user.email, description: session.user.email, icon: "lucide-user-round", disabled: true },
		],
	},
	{
		group: "actions",
		hideLabel: true,
		options: [
			...(installAvailable() ? [{ label: "Install app", icon: "lucide-download", onClick: openInstallGuide }] : []),
			{ label: "Sign out", icon: "lucide-log-out", theme: "red", onClick: confirmSignOut },
		],
	},
]);
</script>
