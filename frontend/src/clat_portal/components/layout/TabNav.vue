<template>
	<!-- The steps: a list on large screens, a scrolling row of pills on phones -->
	<nav aria-label="Admission steps" class="rounded-6 border border-outline-gray-1 bg-surface-base p-2 shadow-sm">
		<ul ref="list" class="flex gap-1 overflow-x-auto lg:flex-col lg:overflow-visible">
			<li v-for="t in tabs" :key="t.key" class="shrink-0">
				<RouterLink
					:to="tabRoute(t.key)"
					class="flex items-center gap-2 whitespace-nowrap rounded-4 px-3 py-2 text-base transition-colors"
					:class="active(t) ? 'bg-clat-accent text-clat-on-accent' : 'text-ink-gray-7 hover:bg-surface-gray-2'"
					:aria-current="active(t) ? 'page' : undefined"
				>
					<span :class="[t.icon, 'size-4 shrink-0']" aria-hidden="true" />
					<span class="flex-1">{{ t.label }}</span>
					<span
						v-if="t.badge"
						class="rounded-full px-2 py-0.5 text-xs-medium tabular-nums"
						:class="badgeClass(t)"
					>{{ t.badge }}</span>
				</RouterLink>
			</li>
		</ul>
	</nav>
</template>

<script setup>
import { nextTick, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useTabs } from "../../composables/useTabs";

const route = useRoute();
const { tabs, tabRoute } = useTabs();
const active = (t) => route.name === t.key;
const list = ref(null);

// phones: the row of steps scrolls sideways, so bring the open one into view
async function showActive() {
	await nextTick();
	list.value?.querySelector("[aria-current=page]")?.scrollIntoView({ block: "nearest", inline: "center" });
}
watch(() => route.name, showActive);
onMounted(showActive);
function badgeClass(t) {
	if (active(t)) return "bg-surface-base text-ink-gray-8";
	return t.attention ? "bg-surface-amber-2 text-ink-amber-7" : "bg-surface-gray-2 text-ink-gray-6";
}
</script>
