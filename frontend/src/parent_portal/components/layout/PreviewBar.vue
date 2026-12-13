<template>
	<!-- Admin preview (Parent Portal Settings > Preview Portal): read-only, as the parent of any student -->
	<div
		class="mb-4 flex flex-wrap items-center gap-x-4 gap-y-2.5 rounded-5 border border-outline-amber-3 bg-surface-amber-1 px-3.5 py-2.5 text-sm text-ink-amber-8"
		role="region"
		aria-label="Admin preview"
	>
		<span class="lucide-eye size-5 shrink-0" aria-hidden="true" />
		<div class="min-w-0 flex-[1_1_260px] leading-relaxed">
			<strong>Preview mode</strong>: viewing as the parent of <strong>{{ session.ward?.full_name }}</strong>
			({{ session.activeWard }}). Payments and downloads are turned off.
			<span v-if="session.previewNotice" class="mt-0.5 block font-semibold">{{ session.previewNotice }}</span>
		</div>
		<div class="flex w-full items-center gap-2 sm:w-auto">
			<Combobox
				v-model="picked"
				class="min-w-0 flex-1 sm:w-60"
				:options="options"
				placeholder="Preview another student…"
				@update:model-value="(v) => v && $emit('select-ward', v)"
			/>
			<Button label="Back to settings" href="/desk/parent-portal-settings" class="shrink-0" />
		</div>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, Combobox } from "frappe-ui";
import { session } from "../../stores/session";

defineEmits(["select-ward"]);

const picked = ref(null);
const options = computed(() =>
	session.previewStudents.map((s) => ({ label: `${s.full_name || s.name} (${s.name})`, value: s.name })),
);
</script>
