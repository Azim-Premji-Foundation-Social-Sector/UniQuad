<template>
	<!-- Team SectionCard contract (title, description, icon, #actions), drawn as the portal's card:
	     card colour, border and Corner Style from Parent Portal Settings. -->
	<section class="pp-card flex h-full flex-col overflow-hidden text-ink-gray-8" :aria-labelledby="title ? headingId : undefined">
		<header v-if="title || $slots.actions" class="pp-card-header flex flex-wrap items-center justify-between gap-2">
			<div class="flex min-w-0 items-center gap-2">
				<span v-if="icon" :class="[icon, 'size-[18px] shrink-0 text-pp-accent']" aria-hidden="true" />
				<div class="min-w-0">
					<h2 :id="headingId" class="truncate text-lg-semibold text-ink-gray-9">{{ title }}</h2>
					<p v-if="description" class="mt-0.5 text-p-sm text-ink-gray-5">{{ description }}</p>
				</div>
			</div>
			<div v-if="$slots.actions" class="flex shrink-0 flex-wrap items-center gap-2">
				<slot name="actions" />
			</div>
		</header>
		<div class="flex flex-1 flex-col" :class="flush ? '' : 'pp-card-pad'">
			<slot />
		</div>
	</section>
</template>

<script setup>
import { useId } from "vue";

defineProps({
	title: { type: String, default: "" },
	description: { type: String, default: "" },
	// lucide-* class, e.g. 'lucide-wallet'
	icon: { type: String, default: "" },
	// No body padding (lists and tables that run edge to edge)
	flush: { type: Boolean, default: false },
});

const headingId = useId();
</script>
