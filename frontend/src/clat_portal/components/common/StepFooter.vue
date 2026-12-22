<template>
	<!-- Bottom of each step: back to the previous step, and the next step's button (if any) -->
	<!-- desktop: no height in the layout (16px gap + 28px row - 44px), so the card above ends level with the
	     left column; PortalLayout keeps 44px below the grid for it -->
	<!-- phones: one row: Back is just its arrow (named for screen readers), so Save draft and Next fit -->
	<div class="mt-4 flex items-center justify-between gap-2 lg:-mb-11 lg:h-7">
		<template v-if="prev">
			<Button class="shrink-0 sm:!hidden" icon="lucide-arrow-left" :aria-label="`Back: ${prev.label}`" :route="tabRoute(prev.key)" />
			<Button class="!hidden sm:!inline-flex" icon-left="lucide-arrow-left" :route="tabRoute(prev.key)">
				Back: {{ prev.label }}
			</Button>
		</template>
		<span v-else />
		<!-- the step's own action (Save draft on the form) sits right beside Next -->
		<div v-if="next || $slots.default" class="flex min-w-0 flex-wrap items-center justify-end gap-2">
			<slot />
			<Button v-if="next" variant="solid" icon-right="lucide-arrow-right" :label="nextLabel" :route="tabRoute(next)" />
		</div>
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
