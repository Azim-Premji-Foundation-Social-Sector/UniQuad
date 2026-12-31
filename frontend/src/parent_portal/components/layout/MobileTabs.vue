<template>
	<!-- Phones: the menu as a bottom tab bar, as in an installed app (the drawer still has the
	     ward switcher and Sign out). Hidden from 768px, where the sidebar is always shown. -->
	<nav
		v-if="items.length > 1"
		class="pp-tabbar fixed inset-x-0 bottom-0 z-30 border-t border-pp-border bg-pp-card md:hidden"
		aria-label="Sections"
	>
		<div class="grid" :style="{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }">
			<RouterLink
				v-for="item in items"
				:key="item.key"
				:to="{ name: item.route, query: { ward: session.activeWard } }"
				class="relative flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium"
				:class="route.name === item.route ? 'text-pp-accent' : 'text-ink-gray-5'"
				:aria-current="route.name === item.route ? 'page' : undefined"
			>
				<span
					v-if="route.name === item.route"
					class="absolute inset-x-6 top-0 h-0.5 rounded-full bg-pp-accent"
					aria-hidden="true"
				/>
				<span class="relative">
					<span :class="[item.icon, 'size-5']" aria-hidden="true" />
					<span
						v-if="item.key === 'attendance' && alertCount"
						class="absolute -right-2 -top-1 size-2 rounded-full bg-pp-danger"
						aria-hidden="true"
					/>
				</span>
				{{ item.short }}
			</RouterLink>
		</div>
	</nav>
</template>

<script setup>
import { computed } from "vue";
import { useRoute } from "vue-router";
import { NAV_ITEMS } from "../../config/nav";
import { session } from "../../stores/session";

const route = useRoute();
const items = computed(() => NAV_ITEMS.filter((i) => session.menu[i.key]));
const alertCount = computed(() => session.alerts.attendance.length);
</script>
