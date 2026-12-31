<template>
	<!-- Sidebar: the parent's wards (switch student) and the menu (Parent Portal Settings > Menu
	     Visibility). Fixed on desktop; a slide-in drawer below 768px. -->
	<div
		v-if="open"
		class="fixed inset-0 z-[35] bg-black/45 md:hidden"
		aria-hidden="true"
		@click="$emit('close')"
	/>
	<aside
		id="pp-sidebar"
		class="pp-sidebar fixed bottom-0 left-0 z-40 flex flex-col overflow-y-auto transition-transform duration-200 md:z-20 md:translate-x-0"
		:class="open ? 'translate-x-0 shadow-2xl' : '-translate-x-full'"
		aria-label="Parent Portal menu"
	>
		<div class="pp-zoom flex-1 px-2 py-4">
			<nav v-if="session.wards.length" aria-label="My wards" class="mb-1 px-0.5">
				<span class="mb-2 block px-2.5 text-[10px] font-bold uppercase tracking-[0.1em] text-ink-gray-5">
					{{ session.wards.length > 1 ? "My wards" : "My ward" }}
				</span>
				<button
					v-for="w in session.wards"
					:key="w.name"
					type="button"
					class="relative mb-1.5 flex min-h-[52px] w-full items-center gap-2.5 overflow-hidden rounded-5 border px-3 py-2.5 text-left transition-colors"
					:class="isActive(w) ? 'border-pp-accent-mid bg-pp-accent-soft' : 'border-pp-border bg-pp-card hover:bg-surface-gray-1'"
					:aria-current="isActive(w) ? 'true' : undefined"
					:disabled="!!session.switchingTo"
					@click="choose(w)"
				>
					<span v-if="isActive(w)" class="absolute inset-y-0 left-0 w-1 bg-pp-accent" aria-hidden="true" />
					<span
						class="flex size-8 shrink-0 items-center justify-center rounded-full border text-sm-bold"
						:class="isActive(w) ? 'border-pp-accent bg-pp-accent text-pp-on-accent' : 'border-pp-border bg-surface-gray-1 text-ink-gray-6'"
						aria-hidden="true"
						>{{ w.initial }}</span
					>
					<span class="min-w-0 flex-1">
						<span class="block truncate text-sm-semibold text-ink-gray-9">{{ w.full_name }}</span>
						<span class="block truncate text-xs text-ink-gray-5">
							{{ w.status ? `${w.status} student` : "Student" }}<template v-if="w.academic_year"> · {{ w.academic_year }}</template>
						</span>
					</span>
					<span v-if="session.switchingTo === w.name" class="lucide-loader-circle size-4 shrink-0 animate-spin text-pp-accent" aria-label="Loading" />
					<span v-else-if="isActive(w)" class="flex size-5 shrink-0 items-center justify-center rounded-full bg-pp-accent text-pp-on-accent" aria-hidden="true">
						<span class="lucide-check size-3.5" />
					</span>
				</button>
			</nav>

			<span class="mb-1.5 mt-4 block px-2.5 text-[10px] font-bold uppercase tracking-[0.1em] text-ink-gray-5">Menu</span>
			<RouterLink
				v-for="item in items"
				:key="item.key"
				:to="{ name: item.route, query: { ward: session.activeWard } }"
				class="mb-0.5 flex items-center gap-2.5 rounded-5 px-3 py-2.5 text-sm-medium transition-colors"
				:class="isCurrent(item) ? 'bg-pp-accent text-pp-on-accent' : 'text-pp-sidebar-text hover:bg-surface-gray-2 hover:text-ink-gray-9'"
				:aria-current="isCurrent(item) ? 'page' : undefined"
				@click="$emit('close')"
			>
				<span :class="[item.icon, 'size-5 shrink-0']" aria-hidden="true" />
				<span class="flex-1">{{ item.label }}</span>
				<span
					v-if="item.key === 'attendance' && alertCount"
					class="rounded-full px-2 py-0.5 text-[10px] font-bold"
					:class="isCurrent(item) ? 'bg-white text-pp-accent' : 'bg-pp-danger text-white'"
					:aria-label="`${alertCount} below threshold`"
					>{{ alertCount }}</span
				>
			</RouterLink>

			<RouterLink
				:to="{ name: 'notifications', query: { ward: session.activeWard } }"
				class="mb-0.5 mt-1 flex items-center gap-2.5 rounded-5 px-3 py-2.5 text-sm-medium transition-colors"
				:class="route.name === 'notifications' || route.name === 'notification-settings' ? 'bg-pp-accent text-pp-on-accent' : 'text-pp-sidebar-text hover:bg-surface-gray-2 hover:text-ink-gray-9'"
				:aria-current="route.name === 'notifications' ? 'page' : undefined"
				@click="$emit('close')"
			>
				<span class="lucide-bell size-5 shrink-0" aria-hidden="true" />
				<span class="flex-1">Notifications</span>
				<span
					v-if="unread"
					class="rounded-full px-2 py-0.5 text-[10px] font-bold"
					:class="route.name === 'notifications' ? 'bg-white text-pp-accent' : 'bg-pp-accent text-pp-on-accent'"
					:aria-label="`${unread} unread`"
					>{{ unread > 99 ? "99+" : unread }}</span
				>
			</RouterLink>

			<hr class="mx-2 my-4 border-pp-border" />
			<button
				type="button"
				class="flex w-full items-center gap-2.5 rounded-5 px-3 py-2.5 text-left text-sm-medium text-pp-accent hover:bg-pp-accent-soft"
				@click="confirmSignOut"
			>
				<span class="lucide-log-out size-5" aria-hidden="true" />
				{{ session.viewAs ? "Exit parent view" : "Sign out" }}
			</button>
		</div>
	</aside>
</template>

<script setup>
import { computed } from "vue";
import { useRoute } from "vue-router";
import { NAV_ITEMS } from "../../config/nav";
import { session } from "../../stores/session";
import { confirmSignOut } from "../../composables/useSignOut";
import { useNotificationFeed } from "../../../shared/notifications/feed";

defineProps({ open: { type: Boolean, default: false } });
const emit = defineEmits(["close", "select-ward"]);

const route = useRoute();
const items = computed(() => NAV_ITEMS.filter((i) => session.menu[i.key]));
const alertCount = computed(() => session.alerts.attendance.length);
const unread = computed(() => useNotificationFeed("parent").state.unread);

const isActive = (w) => (session.switchingTo || session.activeWard) === w.name;
const isCurrent = (item) => route.name === item.route;

function choose(w) {
	emit("close");
	if (!isActive(w)) emit("select-ward", w.name);
}
</script>
