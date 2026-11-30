<template>
	<!-- "Sync to Google Calendar": pick the address, then a progress overlay while the classes
	     are added in batches (the page asks before closing meanwhile). -->
	<Dialog v-model:open="open" title="Sync to My Calendar" size="md" :dismissible="!sync.state.running">
		<div v-if="sync.state.running" class="py-4 text-center" role="status" aria-live="polite">
			<span class="lucide-loader-circle mx-auto mb-3 block size-8 animate-spin text-fp-accent" aria-hidden="true" />
			<p class="text-base-semibold text-ink-gray-9">Syncing to your calendar</p>
			<p class="mt-1 text-sm text-ink-gray-6">{{ sync.state.status }}</p>
			<div class="mx-auto mt-4 h-2 max-w-xs overflow-hidden rounded-full bg-surface-gray-2">
				<div
					class="h-full rounded-full bg-fp-accent transition-[width]"
					:class="sync.state.total ? '' : 'w-1/3 animate-pulse'"
					:style="sync.state.total ? { width: `${percent}%` } : {}"
				/>
			</div>
			<p v-if="sync.state.total" class="mt-2 text-xs text-ink-gray-5">{{ sync.state.done }} of {{ sync.state.total }} sessions · {{ percent }}%</p>
			<p class="mt-3 text-xs text-ink-gray-5">Please don't close or refresh this page.</p>
		</div>
		<template v-else>
			<Alert v-if="sync.state.result" class="mb-4" :theme="ALERT[sync.state.result.tone]" :title="sync.state.result.message" />
			<template v-if="options.length">
				<p class="mb-3 text-p-sm text-ink-gray-6">Calendar invites for your upcoming classes will be sent to:</p>
				<div class="space-y-2" role="radiogroup" aria-label="Email address">
					<label
						v-for="o in options"
						:key="o.value"
						class="flex cursor-pointer items-center gap-3 rounded-5 border p-3"
						:class="email === o.value ? 'border-fp-accent bg-fp-accent-soft' : 'border-fp-border'"
					>
						<input v-model="email" type="radio" name="gcal-email" :value="o.value" class="accent-[var(--fp-accent)]" />
						<span class="min-w-0">
							<span class="block text-sm-semibold text-ink-gray-9">{{ o.label }}</span>
							<span class="block truncate text-xs text-ink-gray-6">{{ o.value }}</span>
						</span>
					</label>
				</div>
			</template>
			<Alert v-else theme="amber" title="No email on file" description="Please update your profile first." />
		</template>
		<template #actions>
			<div v-if="!sync.state.running" class="flex justify-end gap-2">
				<Button :label="sync.state.result ? 'Close' : 'Cancel'" @click="open = false" />
				<Button variant="solid" class="fp-btn-brand" icon-left="lucide-refresh-cw" label="Sync Now" :disabled="!email || isPreview" @click="sync.run(email)" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Alert, Button, Dialog } from "frappe-ui";
import { useCalendarSync } from "../../composables/useCalendarSync";
import { session } from "../../stores/session";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({
	// { official, personal }
	emails: { type: Object, default: () => ({}) },
});

const sync = useCalendarSync();
const ALERT = { success: "green", warning: "amber", danger: "red", info: "blue" };
const isPreview = computed(() => session.isPreview);
const options = computed(() =>
	[
		props.emails.official && { label: "Official Email", value: props.emails.official },
		props.emails.personal && { label: "Personal Email", value: props.emails.personal },
	].filter(Boolean),
);
const email = ref("");
watch(open, (v) => {
	if (v) {
		email.value = options.value[0]?.value || "";
		sync.state.result = null;
	}
});
const percent = computed(() => (sync.state.total ? Math.round((sync.state.done / sync.state.total) * 100) : 0));
</script>
