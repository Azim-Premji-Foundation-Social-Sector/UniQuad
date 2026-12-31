<template>
	<!-- The card with a list's search and filters. Phones show the search and a Filters button; the
	     filters open under it, so the list itself is on the first screen. -->
	<div class="flex flex-wrap items-end gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
		<div class="flex w-full items-end gap-2 sm:contents">
			<div class="min-w-0 flex-1 sm:flex-none"><slot name="search" /></div>
			<Button class="sm:hidden" icon-left="lucide-sliders-horizontal" label="Filters" :aria-expanded="open" @click="open = !open" />
		</div>
		<div class="w-full flex-wrap items-end gap-3 sm:contents" :class="open ? 'flex' : 'hidden'"><slot /></div>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";
import { ref } from "vue";

const props = defineProps({ active: { type: Boolean, default: false } }); // a filter is on: start open on phones
const open = ref(props.active);
</script>
