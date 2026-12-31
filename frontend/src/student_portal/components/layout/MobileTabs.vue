<template>
	<!-- Phones: the main sections as a bottom tab bar, as in an installed app. The last slot is
	     Helpdesk; when the Helpdesk menu is switched off it falls back to "More", which opens the
	     drawer with every page (the top-bar menu button opens it too). Hidden from 768px, where the
	     sidebar is always shown. -->
	<nav class="sp-tabbar fixed inset-x-0 bottom-0 z-30 border-t border-sp-border bg-sp-card md:hidden" aria-label="Sections">
		<div class="grid" :style="{ gridTemplateColumns: `repeat(${tabs.length + (helpdesk ? 0 : 1)}, minmax(0, 1fr))` }">
			<RouterLink
				v-for="item in tabs"
				:key="item.key"
				:to="{ name: item.route }"
				class="relative flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium"
				:class="isCurrent(item) ? 'text-sp-accent' : 'text-ink-gray-5'"
				:aria-current="isCurrent(item) ? 'page' : undefined"
			>
				<span v-if="isCurrent(item)" class="absolute inset-x-5 top-0 h-0.5 rounded-full bg-sp-accent" aria-hidden="true" />
				<span :class="[item.icon, 'size-5']" aria-hidden="true" />
				{{ item.short }}
			</RouterLink>
			<button
				v-if="!helpdesk"
				type="button"
				class="flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium text-ink-gray-5"
				aria-controls="sp-sidebar"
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
const items = computed(() => NAV_ITEMS.filter((i) => i.tab && session.menu[i.key]).slice(0, 4));
// Helpdesk takes the last slot (full label, it fits); null when its menu is off
const helpdesk = computed(() => {
	const item = NAV_ITEMS.find((i) => i.key === "support");
	return item && session.menu.support ? { ...item, short: item.label } : null;
});
const tabs = computed(() => (helpdesk.value ? [...items.value, helpdesk.value] : items.value));
const isCurrent = (item) => route.name === item.route || route.meta.section === item.key;
</script>
