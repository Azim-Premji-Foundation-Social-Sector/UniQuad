<template>
	<!-- Top navbar: brand (Faculty Portal Settings > Branding), dark mode, notifications, account -->
	<header class="fp-nav fixed inset-x-0 top-0 z-30 flex items-center justify-between gap-3 px-3 sm:px-5">
		<div class="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
			<button
				type="button"
				class="flex size-10 shrink-0 items-center justify-center rounded-4 text-fp-nav-text hover:bg-fp-nav-hover md:hidden"
				aria-label="Open menu"
				:aria-expanded="menuOpen"
				aria-controls="fp-sidebar"
				@click="$emit('toggle-menu')"
			>
				<span class="lucide-menu size-5" aria-hidden="true" />
			</button>
			<RouterLink :to="{ name: home }" class="fp-brand flex min-w-0 items-center gap-2.5 text-fp-nav-text">
				<span v-if="settings.show_logo" class="flex size-9 shrink-0 items-center justify-center overflow-hidden rounded-5">
					<img v-if="settings.logo && !logoFailed" :src="settings.logo" alt="" class="size-8 object-contain" @error="logoFailed = true" />
					<span v-else class="lucide-graduation-cap size-6" aria-hidden="true" />
				</span>
				<span class="flex min-w-0 flex-col">
					<span class="truncate text-base-bold leading-tight sm:text-md-bold">{{ brandText }}</span>
					<span class="truncate text-2xs opacity-75">{{ settings.portal_subtitle || "Academic Management" }}</span>
				</span>
			</RouterLink>
		</div>

		<div class="flex shrink-0 items-center gap-1 sm:gap-2">
			<button
				type="button"
				class="flex size-9 items-center justify-center rounded-4 text-fp-nav-text hover:bg-fp-nav-hover"
				:aria-label="isDark ? 'Switch to light mode' : 'Switch to dark mode'"
				:title="isDark ? 'Light mode' : 'Dark mode'"
				@click="toggleDark"
			>
				<span :class="[isDark ? 'lucide-sun' : 'lucide-moon', 'size-5']" aria-hidden="true" />
			</button>
			<NotificationBell
				portal="faculty"
				:attention="attention"
				:centre-route="{ name: 'notifications' }"
				:settings-route="{ name: 'notification-settings' }"
				trigger-class="text-fp-nav-text hover:bg-fp-nav-hover"
			/>
			<Dropdown :options="accountOptions" side="bottom" align="end">
				<button
					type="button"
					class="flex size-9 items-center justify-center overflow-hidden rounded-full border-2 border-white/60 bg-fp-secondary text-base-bold text-fp-on-accent shadow-sm"
					:aria-label="`Account menu for ${session.user.full_name}`"
				>
					<img v-if="session.user.photo && !photoFailed" :src="session.user.photo" alt="" class="size-full object-cover" @error="photoFailed = true" />
					<span v-else>{{ session.user.initial }}</span>
				</button>
			</Dropdown>
		</div>
	</header>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { Dropdown } from "frappe-ui";
import NotificationBell from "../../../shared/notifications/NotificationBell.vue";
import { loadNotifications } from "../../composables/useNotifications";
import { session } from "../../stores/session";
import { firstSection } from "../../router";
import { confirmSignOut } from "../../composables/useSignOut";
import { installAvailable, openInstallGuide } from "../../../shared/pwa";

defineProps({ menuOpen: { type: Boolean, default: false } });
defineEmits(["toggle-menu"]);

const router = useRouter();
const settings = computed(() => session.settings);
const brandText = computed(() => settings.value.nav_brand_text || settings.value.portal_title || "Faculty Portal");
const home = computed(() => firstSection() || "dashboard");
const logoFailed = ref(false);
const photoFailed = ref(false);

// Dark mode: frappe-ui reads data-theme on <html>; "fp-dark" is the old portal's preference key
const isDark = ref(document.documentElement.getAttribute("data-theme") === "dark");
// Settings > Theme can change it too
const themeWatch = new MutationObserver(() => (isDark.value = document.documentElement.getAttribute("data-theme") === "dark"));
themeWatch.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
onBeforeUnmount(() => themeWatch.disconnect());
function toggleDark() {
	isDark.value = !isDark.value;
	document.documentElement.setAttribute("data-theme", isDark.value ? "dark" : "light");
	try {
		localStorage.setItem("fp-dark", isDark.value ? "1" : "0");
	} catch {
		// storage blocked: the choice lasts for this page only
	}
}

const accountOptions = computed(() => [
	{
		group: "account",
		hideLabel: true,
		options: [
			{
				label: session.user.full_name || session.user.email,
				description: [session.faculty?.faculty_id, session.user.email].filter(Boolean).join(" · "),
				icon: "lucide-user-round",
				disabled: true,
			},
		],
	},
	{
		group: "pages",
		hideLabel: true,
		options: [
			{ label: "My Profile", icon: "lucide-user-cog", onClick: () => router.push({ name: "profile" }) },
			{ label: "Settings", icon: "lucide-sliders-horizontal", onClick: () => router.push({ name: "settings" }) },
			...(session.menu.support ? [{ label: "Helpdesk", icon: "lucide-headset", onClick: () => router.push({ name: "support" }) }] : []),
		],
	},
	{
		group: "actions",
		hideLabel: true,
		options: [
			...(installAvailable() && !session.isPreview ? [{ label: "Install app", icon: "lucide-download", onClick: openInstallGuide }] : []),
			{ label: "Sign out", icon: "lucide-log-out", theme: "red", onClick: confirmSignOut },
		],
	},
]);

// "Needs attention" in the bell: pending attendance and condonation requests, worked out live.
// (Announcements arrive as stored notifications now, so they aren't repeated here.)
onMounted(() => setTimeout(loadNotifications, 500));
const attention = computed(() =>
	(session.notifications.items || [])
		.filter((x) => x.type !== "announcement")
		.map((x) => ({
			title: x.title,
			subtitle: x.subtitle,
			icon: x.icon,
			tone: x.priority === "Urgent" ? "danger" : x.priority === "Important" ? "warning" : "info",
			to: x.to,
		})),
);
</script>
