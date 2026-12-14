<template>
	<!-- One uploaded file: type, version and date; View opens it in the preview, the icon downloads it -->
	<div class="inline-flex max-w-full items-center overflow-hidden rounded-md border text-xs" :class="current ? 'border-outline-amber-3 bg-surface-amber-1' : 'border-outline-gray-2 bg-surface-gray-1'">
		<button
			type="button"
			class="flex min-w-0 items-center gap-1.5 px-2 py-1 text-left hover:underline"
			:title="`View ${label}`"
			@click="emit('view')"
		>
			<span class="rounded-sm px-1 py-px text-[10px] font-bold" :class="kind === 'PDF' ? 'bg-surface-red-2 text-ink-red-4' : 'bg-surface-blue-2 text-ink-blue-4'">{{ kind }}</span>
			<span class="truncate font-medium text-ink-gray-8">v{{ version }}</span>
			<span v-if="date" class="whitespace-nowrap text-ink-gray-5">· {{ date }}</span>
		</button>
		<a :href="href" :download="fileName" class="border-l border-outline-gray-2 px-1.5 py-1 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-gray-9" :aria-label="`Download ${label}`" :title="`Download ${label}`">
			<span class="lucide-download block size-3.5" aria-hidden="true" />
		</a>
	</div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
	href: { type: String, required: true }, // same-origin file path (officeLinks.file)
	version: { type: [Number, String], required: true },
	date: { type: String, default: "" },
	label: { type: String, default: "file" },
	current: { type: Boolean, default: false }, // the file in use now (highlighted)
});
const emit = defineEmits(["view"]);
const fileName = computed(() => decodeURIComponent(props.href.split("/").pop() || "document"));
const kind = computed(() => (/\.pdf$/i.test(props.href) ? "PDF" : /\.(png|jpe?g|webp|gif)$/i.test(props.href) ? "IMG" : "FILE"));
</script>
