<template>
	<!-- One key figure. A link when `to` is set (the section is switched on); a button that emits
	     "details" when `details` is set (opens a pop-up list). -->
	<component
		:is="to ? RouterLink : details ? 'button' : 'div'"
		:to="to || undefined"
		:type="details ? 'button' : undefined"
		:aria-label="details ? `${label}: ${value}. Show details` : undefined"
		class="fp-stat-card fp-card group flex min-w-0 flex-col gap-1 p-4 text-left transition-shadow"
		:class="to || details ? 'hover:border-fp-accent-mid hover:shadow-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-fp-accent' : ''"
		@click="details && $emit('details')"
	>
		<div class="mb-1.5 flex items-center justify-between gap-2">
			<span class="text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-6">{{ label }}</span>
			<span class="flex size-8 shrink-0 items-center justify-center rounded-4 border border-fp-border bg-fp-card text-fp-accent">
				<span :class="[icon, 'size-[18px]']" aria-hidden="true" />
			</span>
		</div>
		<slot>
			<div class="truncate text-3xl-bold leading-tight" :class="[empty ? 'text-ink-gray-4' : toneClass]">{{ value }}</div>
		</slot>
		<div class="flex items-end justify-between gap-2">
			<span class="line-clamp-2 text-sm text-ink-gray-6" :title="sub">{{ sub }}</span>
			<span v-if="details" class="inline-flex shrink-0 items-center gap-0.5 text-xs font-semibold text-fp-accent opacity-80 group-hover:opacity-100" aria-hidden="true">
				View <span class="lucide-chevron-right size-3.5" />
			</span>
		</div>
	</component>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";

const props = defineProps({
	label: { type: String, required: true },
	icon: { type: String, default: "lucide-circle" },
	value: { type: [String, Number], default: "—" },
	sub: { type: String, default: "" },
	to: { type: Object, default: null },
	empty: { type: Boolean, default: false },
	// "danger" for an amount owed
	tone: { type: String, default: "" },
	// A button that emits "details" (when there is no `to`)
	details: { type: Boolean, default: false },
});
defineEmits(["details"]);

const toneClass = computed(() => (props.tone === "danger" ? "text-fp-danger" : "text-ink-gray-9"));
</script>
