<template>
	<!-- Sidebar: the faculty member (Show Faculty ID / Department in Sidebar) and the menu.
	     Fixed on desktop, where it can collapse to icons (remembered, key "fp-sidebar-mini");
	     a slide-in drawer below 768px. Sidebar Theme / Position / Width come from the settings. -->
	<div v-if="open" class="fixed inset-0 z-[35] bg-black/45 md:hidden" aria-hidden="true" @click="$emit('close')" />
	<aside
		id="fp-sidebar"
		class="fp-sidebar fixed bottom-0 z-40 flex flex-col overflow-y-auto overflow-x-hidden transition-[transform,width] duration-200 md:z-20 md:translate-x-0"
		:class="[open ? 'translate-x-0 shadow-2xl' : drawerHidden, mini ? 'fp-mini' : '']"
		aria-label="Faculty Portal menu"
	>
		<div class="fp-zoom flex flex-1 flex-col px-2 py-4">
			<!-- Who is signed in -->
			<div
				class="mb-3 flex items-center gap-3 rounded-5 px-2 py-2"
				:class="mini ? 'md:justify-center md:px-0' : ''"
				:title="mini ? session.user.full_name : undefined"
			>
				<span class="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-fp-accent text-base-bold text-fp-on-accent">
					<img v-if="session.user.photo && !photoFailed" :src="session.user.photo" alt="" class="size-full object-cover" @error="photoFailed = true" />
					<span v-else aria-hidden="true">{{ session.user.initial }}</span>
				</span>
				<span class="min-w-0 flex-1" :class="mini ? 'md:hidden' : ''">
					<span class="block truncate text-sm-semibold" :style="{ color: 'var(--fp-menu-hover-text)' }">{{ session.user.full_name }}</span>
					<span v-if="settings.show_faculty_id_sidebar && session.faculty?.faculty_id" class="block truncate text-xs" :style="{ color: 'var(--fp-menu-text)' }">
						{{ session.faculty.faculty_id }}
					</span>
					<span v-if="settings.show_department_sidebar && session.faculty?.department" class="block truncate text-xs" :style="{ color: 'var(--fp-menu-text)' }">
						{{ session.faculty.department }}
					</span>
				</span>
			</div>

			<nav aria-label="Main menu" class="flex-1">
				<template v-for="item in items" :key="item.key">
					<a
						v-if="item.external"
						:href="item.href"
						target="_blank"
						rel="noopener"
						class="fp-nav-item mb-0.5 flex items-center gap-2.5 rounded-5 px-3 py-2.5 text-sm-medium transition-colors"
						:class="mini ? 'md:justify-center md:px-0' : ''"
						:title="mini ? item.label : undefined"
						@click="$emit('close')"
					>
						<span :class="[item.icon, 'fp-nav-icon size-5 shrink-0']" aria-hidden="true" />
						<span class="flex-1" :class="mini ? 'md:sr-only' : ''">{{ item.label }}</span>
						<span v-if="!mini" class="lucide-external-link size-3.5 opacity-60" aria-hidden="true" />
					</a>
					<RouterLink
						v-else
						:to="{ name: item.route }"
						class="fp-nav-item relative mb-0.5 flex items-center gap-2.5 rounded-5 px-3 py-2.5 text-sm-medium transition-colors"
						:class="[isCurrent(item) ? 'active' : '', mini ? 'md:justify-center md:px-0' : '']"
						:aria-current="isCurrent(item) ? 'page' : undefined"
						:title="mini ? item.label : undefined"
						@click="$emit('close')"
					>
						<span :class="[item.icon, 'fp-nav-icon size-5 shrink-0']" aria-hidden="true" />
						<span class="flex-1" :class="mini ? 'md:sr-only' : ''">{{ item.label }}</span>
						<span
							v-if="item.key === 'attendance' && pending"
							class="rounded-full px-2 py-0.5 text-[10px] font-bold"
							:class="[isCurrent(item) ? 'bg-white text-fp-accent' : 'bg-fp-danger text-fp-on-accent', mini ? 'md:absolute md:right-1 md:top-1 md:px-1.5' : '']"
							:aria-label="`${pending} sessions to mark`"
							>{{ pending }}</span
						>
					</RouterLink>
				</template>
			</nav>

			<RouterLink
				:to="{ name: 'notifications' }"
				class="fp-nav-item relative mb-0.5 flex items-center gap-2.5 rounded-5 px-3 py-2.5 text-sm-medium transition-colors"
				:class="[route.name === 'notifications' || route.name === 'notification-settings' ? 'active' : '', mini ? 'md:justify-center md:px-0' : '']"
				:aria-current="route.name === 'notifications' ? 'page' : undefined"
				:title="mini ? 'Notifications' : undefined"
				@click="$emit('close')"
			>
				<span class="lucide-bell fp-nav-icon size-5 shrink-0" aria-hidden="true" />
				<span class="flex-1" :class="mini ? 'md:sr-only' : ''">Notifications</span>
				<span
					v-if="unread"
					class="rounded-full bg-fp-accent px-2 py-0.5 text-[10px] font-bold text-fp-on-accent"
					:class="mini ? 'md:absolute md:right-1 md:top-1 md:px-1.5' : ''"
					:aria-label="`${unread} unread`"
					>{{ unread > 99 ? "99+" : unread }}</span
				>
			</RouterLink>

			<hr class="mx-2 my-3 border-[var(--fp-sidebar-border,var(--fp-border))]" />
			<button
				type="button"
				class="fp-nav-item flex w-full items-center gap-2.5 rounded-5 px-3 py-2.5 text-left text-sm-medium"
				:class="mini ? 'md:justify-center md:px-0' : ''"
				:title="mini ? 'Sign out' : undefined"
				@click="confirmSignOut"
			>
				<span class="lucide-log-out fp-nav-icon size-5 shrink-0" aria-hidden="true" />
				<span :class="mini ? 'md:sr-only' : ''">Sign out</span>
			</button>
			<button
				v-if="canExpand"
				type="button"
				class="fp-nav-item mt-1 hidden w-full items-center gap-2.5 rounded-5 px-3 py-2.5 text-left text-sm-medium md:flex"
				:class="mini ? 'justify-center px-0' : ''"
				:aria-label="mini ? 'Expand sidebar' : 'Collapse sidebar'"
				:title="mini ? 'Expand sidebar' : 'Collapse sidebar'"
				@click="$emit('toggle-mini')"
			>
				<span :class="[collapseIcon, 'fp-nav-icon size-5 shrink-0']" aria-hidden="true" />
				<span v-if="!mini">Collapse</span>
			</button>
		</div>
	</aside>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import { NAV_ITEMS } from "../../config/nav";
import { session } from "../../stores/session";
import { confirmSignOut } from "../../composables/useSignOut";
import { useNotificationFeed } from "../../../shared/notifications/feed";

const props = defineProps({
	open: { type: Boolean, default: false },
	mini: { type: Boolean, default: false },
	// False on tablets, where the sidebar always shows icons only
	canExpand: { type: Boolean, default: true },
});
defineEmits(["close", "toggle-mini"]);

const route = useRoute();
const settings = computed(() => session.settings);
const photoFailed = ref(false);
const right = computed(() => settings.value.sidebar_position === "Right");
// Off-screen on phones, on the side the sidebar sits
const drawerHidden = computed(() => (right.value ? "translate-x-full md:translate-x-0" : "-translate-x-full"));
const collapseIcon = computed(() => {
	const towardsEdge = props.mini !== right.value;
	return towardsEdge ? "lucide-panel-left-open" : "lucide-panel-left-close";
});

// Menu items the settings leave on; LMS (Faculty Portal Settings > LMS) opens in a new tab
const items = computed(() => {
	const list = NAV_ITEMS.filter((i) => session.menu[i.key]);
	if (settings.value.enable_lms_navigation && settings.value.lms_url) {
		const at = list.findIndex((i) => i.key === "support");
		const lms = { key: "lms", label: "LMS", icon: "lucide-school", external: true, href: settings.value.lms_url };
		list.splice(at < 0 ? list.length : at, 0, lms);
	}
	return list;
});
const pending = computed(() => session.notifications.pendingSessions);
const unread = computed(() => useNotificationFeed("faculty").state.unread);
const isCurrent = (item) => route.name === item.route || route.meta.section === item.key;
</script>
