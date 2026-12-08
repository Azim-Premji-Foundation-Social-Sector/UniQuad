<template>
	<!-- Latest announcements, one at a time (Student Portal Settings > Announcements Ticker) -->
	<component
		:is="to ? RouterLink : 'div'"
		v-if="items.length"
		:to="to || undefined"
		class="sp-card flex min-h-11 items-center gap-3 px-3 py-2 sm:px-4"
		aria-label="Latest announcements"
	>
		<span class="flex shrink-0 items-center gap-1.5 rounded-full bg-sp-accent px-2.5 py-0.5 text-xs-semibold text-sp-on-accent">
			<span class="lucide-megaphone size-3.5" aria-hidden="true" /><span class="max-sm:hidden">Notices</span>
		</span>
		<span class="relative min-w-0 flex-1 overflow-hidden" aria-live="polite">
			<Transition
				mode="out-in"
				enter-from-class="translate-y-2 opacity-0"
				enter-active-class="transition duration-300 motion-reduce:transition-none"
				leave-to-class="-translate-y-2 opacity-0"
				leave-active-class="transition duration-200 motion-reduce:transition-none"
			>
				<span :key="current.name" class="flex items-center gap-2 text-sm text-ink-gray-8">
					<StatusBadge v-if="current.priority && current.priority !== 'Normal'" :status="current.priority" :tone="current.priority === 'Urgent' ? 'danger' : 'warning'" :icon="false" />
					<span class="truncate">{{ current.title }}</span>
					<span class="hidden shrink-0 text-xs text-ink-gray-5 sm:inline">{{ current.publish_fmt }}</span>
				</span>
			</Transition>
		</span>
		<template v-if="to">
			<span class="shrink-0 text-xs-semibold text-sp-accent max-sm:hidden">View all</span>
			<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
		</template>
	</component>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import StatusBadge from "../common/StatusBadge.vue";

const props = defineProps({
	// [{ name, title, priority, publish_fmt }]
	items: { type: Array, default: () => [] },
	// where a click goes; null when the Announcements page is switched off
	to: { type: Object, default: null },
});

const index = ref(0);
const current = computed(() => props.items[index.value % Math.max(props.items.length, 1)] || {});
let timer = null;
onMounted(() => {
	if (props.items.length > 1 && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
		timer = setInterval(() => (index.value += 1), 5000);
	}
});
onBeforeUnmount(() => clearInterval(timer));
</script>
