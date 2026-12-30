<template>
	<!-- One key figure. A link when `to` is set (the section is switched on); a button that opens
	     something (emits click) when `button` is set. -->
	<component
		:is="to ? RouterLink : button ? 'button' : 'div'"
		:to="to || undefined"
		:type="button && !to ? 'button' : undefined"
		class="pp-stat-card pp-card flex h-full min-w-0 flex-col gap-1 p-4 transition-[box-shadow,transform] duration-150 ease-out"
		:class="to || button ? 'text-left hover:border-pp-accent-mid hover:shadow-md active:scale-[0.98]' : ''"
	>
		<div class="mb-1.5 flex items-center justify-between gap-2">
			<span class="min-w-0 truncate text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-6" :title="label">{{ label }}</span>
			<span class="flex size-8 shrink-0 items-center justify-center rounded-4 border border-pp-border bg-pp-card text-pp-accent">
				<span :class="[icon, 'size-[18px]']" aria-hidden="true" />
			</span>
		</div>
		<slot>
			<div class="truncate text-3xl-bold leading-tight" :class="[empty ? 'text-ink-gray-4' : toneClass]">{{ value }}</div>
		</slot>
		<div class="mt-auto line-clamp-2 text-sm text-ink-gray-6" :title="sub">{{ sub }}</div>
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
	button: { type: Boolean, default: false },
	empty: { type: Boolean, default: false },
	// "danger" for an amount owed
	tone: { type: String, default: "" },
});

const toneClass = computed(() => (props.tone === "danger" ? "text-pp-danger" : "text-ink-gray-9"));
</script>
