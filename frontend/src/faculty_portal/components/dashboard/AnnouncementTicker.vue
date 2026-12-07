<template>
	<!-- Latest announcements in one line (Faculty Portal Settings > Announcements Ticker) -->
	<RouterLink
		v-if="items.length"
		:to="{ name: 'communication' }"
		class="fp-card flex items-center gap-3 px-4 py-2.5 hover:border-fp-accent-mid"
		aria-label="Latest announcements"
	>
		<span class="flex shrink-0 items-center gap-1.5 rounded-full bg-fp-accent px-2.5 py-0.5 text-xs-semibold text-fp-on-accent">
			<span class="lucide-megaphone size-3.5" aria-hidden="true" />Announcements
		</span>
		<span class="relative min-w-0 flex-1 overflow-hidden" aria-live="polite">
			<Transition
				mode="out-in"
				enter-from-class="translate-y-2 opacity-0"
				enter-active-class="transition duration-300"
				leave-to-class="-translate-y-2 opacity-0"
				leave-active-class="transition duration-200"
			>
				<span :key="current.name" class="flex items-center gap-2 text-sm text-ink-gray-8">
					<StatusBadge v-if="current.priority !== 'Normal'" :status="current.priority" :tone="current.priority === 'Urgent' ? 'danger' : 'warning'" :icon="false" />
					<span class="truncate">{{ current.title }}</span>
					<span class="hidden shrink-0 text-xs text-ink-gray-5 sm:inline">{{ current.publish_fmt }}</span>
				</span>
			</Transition>
		</span>
		<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
	</RouterLink>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import StatusBadge from "../common/StatusBadge.vue";

const props = defineProps({
	// [{ name, title, priority, publish_fmt }]
	items: { type: Array, default: () => [] },
});

const index = ref(0);
const current = computed(() => props.items[index.value % Math.max(props.items.length, 1)] || {});
let timer = null;
onMounted(() => {
	if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
		timer = setInterval(() => (index.value += 1), 5000);
	}
});
onBeforeUnmount(() => clearInterval(timer));
</script>
