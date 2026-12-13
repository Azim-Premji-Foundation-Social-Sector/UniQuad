<template>
	<!-- Save Changes / Discard for a sheet, with what happened last -->
	<div class="flex flex-wrap items-center gap-2 border-b border-fp-border px-4 py-2.5" role="region" aria-label="Unsaved changes">
		<Button
			variant="solid"
			class="fp-btn-brand"
			icon-left="lucide-save"
			:loading="saving"
			:disabled="!count || saving"
			@click="$emit('save')"
		>
			Save Changes
			<span v-if="count" class="ml-1 rounded-full bg-white/25 px-1.5 text-xs font-bold">{{ count }}</span>
		</Button>
		<Button icon-left="lucide-undo-2" label="Discard" :disabled="!count || saving" @click="$emit('discard')" />
		<span v-if="line" class="flex min-w-0 items-center gap-1.5 text-sm" :class="tone" aria-live="polite">
			<span :class="[icon, 'size-4 shrink-0', status?.kind === 'saving' ? 'animate-spin' : '']" aria-hidden="true" />
			<span class="min-w-0">{{ line }}</span>
		</span>
		<span class="ml-auto hidden text-xs text-ink-gray-5 lg:inline">Ctrl + S saves</span>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";

const props = defineProps({
	count: { type: Number, default: 0 },
	saving: { type: Boolean, default: false },
	// { kind: saving | ok | error, text }
	status: { type: Object, default: null },
});
defineEmits(["save", "discard"]);

const line = computed(() => {
	if (props.status && (props.status.kind !== "ok" || !props.count)) return props.status.text;
	return props.count ? `${props.count} unsaved change(s)` : "";
});
const icon = computed(
	() => ({ saving: "lucide-loader-circle", ok: "lucide-circle-check", error: "lucide-circle-alert" })[props.status?.kind] || "lucide-pencil-line",
);
const tone = computed(
	() => ({ ok: "text-fp-success", error: "text-fp-danger", saving: "text-ink-gray-6" })[props.status?.kind] || "text-fp-warning",
);
</script>
