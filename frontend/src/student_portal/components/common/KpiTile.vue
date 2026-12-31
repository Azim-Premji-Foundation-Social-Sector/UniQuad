<template>
	<!-- One key figure. A link when `to` is set (the section is switched on). -->
	<component
		:is="to ? RouterLink : 'div'"
		:to="to || undefined"
		class="sp-stat-card sp-card flex min-w-0 flex-col gap-1 p-4 transition-shadow"
		:class="to ? 'hover:border-sp-accent-mid hover:shadow-md' : ''"
	>
		<div class="mb-1.5 flex items-center justify-between gap-2">
			<span class="text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-6">{{ label }}</span>
			<span class="flex size-8 shrink-0 items-center justify-center rounded-4 border border-sp-border bg-sp-card text-sp-accent">
				<span :class="[icon, 'size-[18px]']" aria-hidden="true" />
			</span>
		</div>
		<slot>
			<div class="truncate text-3xl-bold leading-tight" :class="[empty ? 'text-ink-gray-4' : toneClass]">{{ value }}</div>
		</slot>
		<div class="line-clamp-2 text-sm text-ink-gray-6" :title="sub">{{ sub }}</div>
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
});

const toneClass = computed(() => (props.tone === "danger" ? "text-sp-danger" : "text-ink-gray-9"));
</script>
