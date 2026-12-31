<template>
	<!-- Placeholder in the shape of a two-column form while it loads: optional tab row, then sections
	     of label + input pairs. Used by the CLAT portal and the CLAT office app. -->
	<div role="status" aria-busy="true" aria-live="polite">
		<span class="sr-only">{{ label }}</span>
		<div v-if="tabs" class="mb-5 flex gap-5 overflow-hidden border-b border-outline-gray-1 pb-2.5">
			<Skeleton v-for="i in tabs" :key="i" class="h-4 shrink-0" :class="i % 2 ? 'w-20' : 'w-28'" />
		</div>
		<div :class="carded ? 'space-y-4' : 'space-y-6'">
			<div
				v-for="s in sections"
				:key="s"
				:class="carded ? 'rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm sm:p-5' : 'border-t border-outline-gray-1 pt-4 first:border-t-0 first:pt-0'"
			>
				<Skeleton class="h-5 w-44" />
				<Skeleton v-if="notes" class="mt-2 h-3 w-full max-w-lg" />
				<div class="mt-4 grid gap-4 sm:grid-cols-2">
					<div v-for="f in fields" :key="f" class="space-y-1.5">
						<Skeleton class="h-3" :class="f % 3 ? 'w-28' : 'w-40'" />
						<Skeleton class="h-7 w-full" />
					</div>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { Skeleton } from "frappe-ui";

defineProps({
	sections: { type: Number, default: 3 }, // how many form sections to draw
	fields: { type: Number, default: 6 }, // label + input pairs per section
	tabs: { type: Number, default: 0 }, // tab labels above the form (0: none)
	notes: { type: Boolean, default: true }, // a line under each section heading
	carded: { type: Boolean, default: false }, // each section in its own card (office forms)
	label: { type: String, default: "Loading…" }, // read out by screen readers
});
</script>
