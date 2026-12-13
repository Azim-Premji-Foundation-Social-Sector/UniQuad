<template>
	<!-- "Sync to My Calendar": Google Calendar invites for upcoming classes to one of the student's
	     own e-mail addresses (the server accepts only those) -->
	<Dialog v-model:open="open" size="md" title="Sync to My Calendar" icon="lucide-refresh-cw">
			<p class="mb-3 text-p-sm text-ink-gray-6">
				Choose which email to send your class schedule invites to. You'll receive a Google Calendar invite for each upcoming session — accept it once and it stays synced.
			</p>
			<div v-if="emails.length" class="space-y-2" role="radiogroup" aria-label="Email">
				<label
					v-for="e in emails"
					:key="e.email"
					class="flex min-h-12 cursor-pointer items-center gap-3 rounded-5 border px-3 py-2"
					:class="email === e.email ? 'border-sp-accent bg-sp-accent-soft' : 'border-sp-border'"
				>
					<input v-model="email" type="radio" name="gcal-email" :value="e.email" class="size-4" />
					<span class="min-w-0">
						<span class="block text-sm-semibold text-ink-gray-9">{{ e.kind }}</span>
						<span class="block break-all text-xs text-ink-gray-5">{{ e.email }}</span>
					</span>
				</label>
			</div>
			<p v-else class="flex items-center gap-2 rounded-4 bg-sp-warning-soft px-3 py-2 text-sm text-sp-warning" role="alert">
				<span class="lucide-triangle-alert size-4 shrink-0" aria-hidden="true" />No email on file. Please update your profile first.
			</p>
		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button v-if="emails.length" variant="solid" class="sp-btn-brand" icon-left="lucide-refresh-cw" label="Sync Now" :loading="busy" :disabled="!email" @click="sync" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from "vue";
import { Button, Dialog } from "frappe-ui";
import { homeApi } from "../../services/home";
import { notify } from "../../utils/notify";

const props = defineProps({
	// [{ kind: "Official Email" | "Personal Email", email }]
	emails: { type: Array, default: () => [] },
});
const open = defineModel("open", { type: Boolean, default: false });

const email = ref("");
const busy = ref(false);
watch(open, (v) => v && (email.value = props.emails[0]?.email || ""), { immediate: true });

async function sync() {
	busy.value = true;
	try {
		const r = (await homeApi.syncCalendar(email.value)) || {};
		open.value = false;
		if (r.synced) notify.success(`Calendar invites sent for ${r.synced} session(s) to ${email.value}.`);
		else notify.info(r.error || r.message || "No upcoming sessions to sync.");
	} catch (err) {
		notify.error(err, "Sync failed. Please try again.");
	} finally {
		busy.value = false;
	}
}
</script>
