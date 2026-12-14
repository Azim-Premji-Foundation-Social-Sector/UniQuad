<template>
	<!-- Bottom of each step: back to the previous step, and the next step's button (if any) -->
	<div class="mt-4 flex flex-wrap items-center justify-between gap-2">
		<Button v-if="prev" icon-left="lucide-arrow-left" :route="tabRoute(prev.key)">
			Back<span class="hidden sm:inline">: {{ prev.label }}</span>
		</Button>
		<span v-else />
		<Button v-if="next" variant="solid" icon-right="lucide-arrow-right" :label="nextLabel" :route="tabRoute(next)" />
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useTabs } from "../../composables/useTabs";

const props = defineProps({
	next: { type: String, default: "" }, // tab key of the next step, "" for none
	nextLabel: { type: String, default: "Next" },
});
const route = useRoute();
const { tabs, tabRoute } = useTabs();
const prev = computed(() => {
	const i = tabs.value.findIndex((t) => t.key === route.name);
	return i > 0 ? tabs.value[i - 1] : null;
});
const next = computed(() => (props.next && tabs.value.some((t) => t.key === props.next) ? props.next : ""));
</script>
