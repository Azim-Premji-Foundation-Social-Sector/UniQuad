<template>
	<!-- View one file, or compare the original with the re-upload side by side; verify from here -->
	<Dialog v-model:open="open" :title="title" size="7xl">
		<div class="grid gap-4" :class="panes.length > 1 ? 'lg:grid-cols-2' : ''">
			<div v-for="p in panes" :key="p.href" class="flex min-w-0 flex-col overflow-hidden rounded-lg border" :class="p.current ? 'border-outline-amber-3' : 'border-outline-gray-2'">
				<div class="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2" :class="p.current ? 'border-outline-amber-2 bg-surface-amber-1' : 'border-outline-gray-2 bg-surface-gray-1'">
					<div class="min-w-0">
						<div class="text-sm font-semibold text-ink-gray-9">{{ p.title }}</div>
						<div class="text-xs text-ink-gray-5">{{ p.meta }}</div>
						<p v-if="p.remarks" class="mt-0.5 text-xs text-ink-red-4">Remark: {{ p.remarks }}</p>
					</div>
					<div class="flex gap-1.5">
						<Button size="sm" variant="ghost" icon="lucide-external-link" :href="p.href" aria-label="Open in a new tab" />
						<a :href="p.href" download class="inline-flex size-7 items-center justify-center rounded-md text-ink-gray-6 hover:bg-surface-gray-3" aria-label="Download"><span class="lucide-download size-4" aria-hidden="true" /></a>
					</div>
				</div>
				<img v-if="isImage(p.href)" :src="p.href" :alt="p.title" class="h-[65vh] w-full bg-surface-gray-2 object-contain" />
				<iframe v-else :src="p.href" :title="p.title" class="h-[65vh] w-full bg-surface-gray-2" />
			</div>
		</div>
		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<Button label="Close" @click="open = false" />
				<template v-if="canWrite">
					<Button theme="red" variant="subtle" icon-left="lucide-undo-2" label="Return for correction" @click="emit('return')" />
					<Button theme="green" variant="solid" icon-left="lucide-check" label="Verify" @click="emit('verify')" />
				</template>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog } from "frappe-ui";

defineProps({
	title: { type: String, default: "Document" },
	// [{ href (same-origin path), title, meta, remarks?, current? }]
	panes: { type: Array, default: () => [] },
	canWrite: { type: Boolean, default: false },
});
const emit = defineEmits(["verify", "return"]);
const open = defineModel("open", { type: Boolean, default: false });
const isImage = (href) => /\.(png|jpe?g|webp|gif)$/i.test(href);
</script>
