<template>
	<!-- Sidebar: the student (Show Student ID in Sidebar) and the menu, grouped as the old portal:
	     Academics / Examinations / Services are collapsible groups, one open at a time; the group of the
	     current page opens by itself, and the open group is remembered (key "sp-navgroup").
	     Fixed on desktop, where it can collapse to icons (remembered, key "sp-sidebar-mini");
	     a slide-in drawer below 768px. Sidebar Theme / Position / Width come from the settings. -->
	<div v-if="open" class="fixed inset-0 z-[35] bg-black/45 md:hidden" aria-hidden="true" @click="$emit('close')" />
	<aside
		id="sp-sidebar"
		class="sp-sidebar fixed bottom-0 z-40 flex flex-col overflow-y-auto overflow-x-hidden transition-[transform,width] duration-200 md:z-20 md:translate-x-0"
		:class="[open ? 'translate-x-0 shadow-2xl' : drawerHidden, mini ? 'sp-mini' : '']"
		aria-label="Student Portal menu"
	>
		<div class="sp-zoom flex flex-1 flex-col px-2 py-4">
			<!-- Who is signed in -->
			<div
				class="mb-3 flex items-center gap-3 rounded-5 px-2 py-2"
				:class="mini ? 'md:justify-center md:px-0' : ''"
				:title="mini ? session.user.full_name : undefined"
			>
				<span class="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-sp-accent text-base-bold text-sp-on-accent">
					<img v-if="session.user.photo && !photoFailed" :src="session.user.photo" alt="" class="size-full object-cover" @error="photoFailed = true" />
					<span v-else aria-hidden="true">{{ session.user.initial }}</span>
				</span>
				<span class="min-w-0 flex-1" :class="mini ? 'md:hidden' : ''">
					<span class="block truncate text-sm-semibold" :style="{ color: 'var(--sp-menu-hover-text)' }">{{ session.user.full_name }}</span>
					<span v-if="settings.show_student_id_sidebar && session.student?.student_id" class="block truncate text-xs" :style="{ color: 'var(--sp-menu-text)' }">
						{{ session.student.student_id }}
					</span>
					<span v-if="session.student?.programme" class="block truncate text-xs" :style="{ color: 'var(--sp-menu-text)' }">
						{{ session.student.programme }}
					</span>
				</span>
			</div>

			<nav aria-label="Main menu" class="flex-1">
				<template v-for="group in groups" :key="group.key">
					<!-- Ungrouped items (Dashboard, Announcements, Fees) -->
					<template v-if="!group.label">
						<RouterLink v-for="item in group.items" :key="item.key" v-bind="linkAttrs(item)" @click="$emit('close')">
							<span :class="[item.icon, 'sp-nav-icon size-5 shrink-0']" aria-hidden="true" />
							<span class="flex-1 truncate" :class="mini ? 'md:sr-only' : ''">{{ item.label }}</span>
						</RouterLink>
					</template>

					<!-- Collapsible group. Collapsed to icons (desktop), every item icon stays visible, so no page
					     is out of reach. -->
					<div v-else class="sp-nav-group" :class="{ open: isOpen(group), flat }">
						<hr v-if="flat" class="mx-2 my-2 border-[var(--sp-sidebar-border,var(--sp-border))]" />
						<button
							v-else
							type="button"
							class="sp-nav-item sp-nav-group-header mb-0.5 flex w-full items-center gap-2.5 rounded-5 px-3 py-2.5 text-left text-sm-medium transition-colors"
							:class="hasCurrent(group) && !isOpen(group) ? 'has-current' : ''"
							:aria-expanded="isOpen(group) ? 'true' : 'false'"
							:aria-controls="`sp-group-${group.key}`"
							@click="toggleGroup(group.key)"
						>
							<span :class="[group.icon || 'lucide-folder', 'sp-nav-icon size-5 shrink-0']" aria-hidden="true" />
							<span class="flex-1 truncate">{{ group.label }}</span>
							<span v-if="hasCurrent(group) && !isOpen(group)" class="size-1.5 shrink-0 rounded-full bg-sp-accent" aria-hidden="true" />
							<span class="sr-only" v-if="hasCurrent(group) && !isOpen(group)">(current page is in this group)</span>
							<span
								class="lucide-chevron-down size-4 shrink-0 opacity-70 transition-transform duration-200"
								:class="isOpen(group) ? 'rotate-180' : ''"
								aria-hidden="true"
							/>
						</button>
						<div
							:id="`sp-group-${group.key}`"
							class="grid transition-[grid-template-rows] duration-200 ease-out"
							:style="{ gridTemplateRows: isShown(group) ? '1fr' : '0fr' }"
							:inert="!isShown(group)"
						>
							<div class="min-h-0 overflow-hidden">
								<div :class="flat ? '' : 'mb-1 ml-[21px] border-l border-[var(--sp-sidebar-border,var(--sp-border))] pl-1.5'">
									<RouterLink v-for="item in group.items" :key="item.key" v-bind="linkAttrs(item)" @click="$emit('close')">
										<span :class="[item.icon, 'sp-nav-icon size-5 shrink-0']" aria-hidden="true" />
										<span class="flex-1 truncate" :class="mini ? 'md:sr-only' : ''">{{ item.label }}</span>
									</RouterLink>
								</div>
							</div>
						</div>
					</div>
				</template>
			</nav>

			<RouterLink
				:to="{ name: 'notifications' }"
				class="sp-nav-item relative mb-0.5 flex items-center gap-2.5 rounded-5 px-3 py-2.5 text-sm-medium transition-colors"
				:class="[route.name === 'notifications' || route.name === 'notification-settings' ? 'active' : '', mini ? 'md:justify-center md:px-0' : '']"
				:aria-current="route.name === 'notifications' ? 'page' : undefined"
				:title="mini ? 'Notifications' : undefined"
				@click="$emit('close')"
			>
				<span class="lucide-bell sp-nav-icon size-5 shrink-0" aria-hidden="true" />
				<span class="flex-1" :class="mini ? 'md:sr-only' : ''">Notifications</span>
				<span
					v-if="unread"
					class="rounded-full bg-sp-accent px-2 py-0.5 text-[10px] font-bold text-sp-on-accent"
					:class="mini ? 'md:absolute md:right-1 md:top-1 md:px-1.5' : ''"
					:aria-label="`${unread} unread`"
					>{{ unread > 99 ? "99+" : unread }}</span
				>
			</RouterLink>

			<hr class="mx-2 my-3 border-[var(--sp-sidebar-border,var(--sp-border))]" />
			<button
				type="button"
				class="sp-nav-item flex w-full items-center gap-2.5 rounded-5 px-3 py-2.5 text-left text-sm-medium"
				:class="mini ? 'md:justify-center md:px-0' : ''"
				:title="mini ? 'Sign out' : undefined"
				@click="confirmSignOut"
			>
				<span class="lucide-log-out sp-nav-icon size-5 shrink-0" aria-hidden="true" />
				<span :class="mini ? 'md:sr-only' : ''">Sign out</span>
			</button>
			<button
				v-if="canExpand"
				type="button"
				class="sp-nav-item mt-1 hidden w-full items-center gap-2.5 rounded-5 px-3 py-2.5 text-left text-sm-medium md:flex"
				:class="mini ? 'justify-center px-0' : ''"
				:aria-label="mini ? 'Expand sidebar' : 'Collapse sidebar'"
				:title="mini ? 'Expand sidebar' : 'Collapse sidebar'"
				@click="$emit('toggle-mini')"
			>
				<span :class="[collapseIcon, 'sp-nav-icon size-5 shrink-0']" aria-hidden="true" />
				<span v-if="!mini">Collapse</span>
			</button>
		</div>
	</aside>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { NAV_GROUPS } from "../../config/nav";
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

// Menu items the settings leave on (hidden pages are reached by link only); empty groups drop out
const groups = computed(() =>
	NAV_GROUPS.map((g) => ({ ...g, items: g.items.filter((i) => !i.hidden && session.menu[i.key]) })).filter((g) => g.items.length),
);
const unread = computed(() => useNotificationFeed("student").state.unread);
const isCurrent = (item) => route.name === item.route || route.meta.section === item.key;

// One menu link's attributes (same look in and out of groups)
const linkAttrs = (item) => ({
	to: { name: item.route },
	class: [
		"sp-nav-item relative mb-0.5 flex items-center gap-2.5 rounded-5 px-3 py-2.5 text-sm-medium transition-colors",
		isCurrent(item) ? "active" : "",
		props.mini ? "md:justify-center md:px-0" : "",
	],
	"aria-current": isCurrent(item) ? "page" : undefined,
	title: props.mini ? item.label : undefined,
});

// Desktop width, where `mini` applies (its classes are md: only). Below it the drawer is always full width,
// so groups stay collapsible there even when the desktop sidebar is set to icons.
const desktopQuery = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(min-width: 768px)") : null;
const isDesktop = ref(desktopQuery ? desktopQuery.matches : true);
const onDesktopChange = (e) => (isDesktop.value = e.matches);
desktopQuery?.addEventListener?.("change", onDesktopChange);
onBeforeUnmount(() => desktopQuery?.removeEventListener?.("change", onDesktopChange));
const flat = computed(() => props.mini && isDesktop.value);

// Collapsible groups: one open at a time (as the old portal), remembered across visits. Storage can be
// blocked (private mode), so every access is guarded and the menu still works without it.
const GROUP_KEY = "sp-navgroup";
const readOpenGroup = () => {
	try {
		return localStorage.getItem(GROUP_KEY) || "";
	} catch (e) {
		return "";
	}
};
const openGroup = ref(readOpenGroup());
watch(openGroup, (key) => {
	try {
		localStorage.setItem(GROUP_KEY, key);
	} catch (e) {
		/* not remembered; the menu still works */
	}
});
const hasCurrent = (group) => group.items.some(isCurrent);
const isOpen = (group) => openGroup.value === group.key;
const isShown = (group) => flat.value || isOpen(group);
const toggleGroup = (key) => (openGroup.value = openGroup.value === key ? "" : key);
// The group of the current page opens by itself, on load and when a link elsewhere (dashboard card,
// notification) leads into another group.
const currentGroup = computed(() => groups.value.find((g) => g.label && hasCurrent(g))?.key || "");
watch(currentGroup, (key) => key && (openGroup.value = key), { immediate: true });
</script>
