<template>
	<!-- Phones: the main sections as a bottom tab bar, as in an installed app; "More" opens the
	     drawer with every page. Hidden from 768px, where the sidebar is always shown. -->
	<nav class="fp-tabbar fixed inset-x-0 bottom-0 z-30 border-t border-fp-border bg-fp-card md:hidden" aria-label="Sections">
		<div class="grid" :style="{ gridTemplateColumns: `repeat(${items.length + 1}, minmax(0, 1fr))` }">
			<RouterLink
				v-for="item in items"
				:key="item.key"
				:to="{ name: item.route }"
				class="relative flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium"
				:class="isCurrent(item) ? 'text-fp-accent' : 'text-ink-gray-5'"
				:aria-current="isCurrent(item) ? 'page' : undefined"
			>
				<span v-if="isCurrent(item)" class="absolute inset-x-5 top-0 h-0.5 rounded-full bg-fp-accent" aria-hidden="true" />
				<span class="relative">
					<span :class="[item.icon, 'size-5']" aria-hidden="true" />
					<span
						v-if="item.key === 'attendance' && session.notifications.pendingSessions"
						class="absolute -right-2 -top-1 size-2 rounded-full bg-fp-danger"
						aria-hidden="true"
					/>
				</span>
				{{ item.short }}
			</RouterLink>
			<button
				type="button"
				class="flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium text-ink-gray-5"
				aria-controls="fp-sidebar"
				@click="$emit('more')"
			>
				<span class="lucide-ellipsis size-5" aria-hidden="true" />
				More
			</button>
		</div>
	</nav>
</template>

<script setup>
import { computed } from "vue";
import { useRoute } from "vue-router";
import { NAV_ITEMS } from "../../config/nav";
import { session } from "../../stores/session";

defineEmits(["more"]);
const route = useRoute();
const items = computed(() => NAV_ITEMS.filter((i) => i.tab && session.menu[i.key]));
const isCurrent = (item) => route.name === item.route || route.meta.section === item.key;
</script>
