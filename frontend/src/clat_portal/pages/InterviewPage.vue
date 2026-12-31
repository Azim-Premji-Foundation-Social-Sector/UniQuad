<template>
	<SectionCard title="Online verification interview">
		<template v-if="i" #header-right>
			<Badge v-if="i.status === 'Rescheduled'" theme="amber" label="Rescheduled" />
		</template>
		<template v-if="!i">
			<p class="text-p-base text-ink-gray-8">
				{{ s.profile.form_submitted_on
					? "Your interview has not been scheduled yet. You will receive the date, time and meeting link by email, and they will appear here."
					: "Your online verification interview is scheduled after you submit the application form with all documents. The date, time and meeting link will then be emailed to you and shown here." }}
			</p>
			<p class="mt-2 text-p-sm text-ink-gray-5">Please check your spam folder if the mail does not reach your inbox.</p>
		</template>
		<template v-else>
			<div class="grid gap-4 md:grid-cols-[1fr_1.3fr]">
				<div class="rounded-5 bg-clat-accent-soft p-4">
					<div class="clat-serif text-2xl-semibold text-clat-accent">{{ fmtDate(i.date) }}</div>
					<div class="mt-1 text-lg-medium text-ink-gray-9">{{ interviewTime(i) }}</div>
					<div class="mt-1 text-sm text-ink-gray-6">on {{ i.platform }}</div>
				</div>
				<div class="space-y-2 rounded-5 border border-outline-gray-1 p-4">
					<div v-for="[label, value] in rows" :key="label" class="flex items-center justify-between gap-2">
						<span class="text-sm text-ink-gray-5">{{ label }}</span>
						<span class="flex items-center gap-1">
							<b class="text-base-semibold tabular-nums text-ink-gray-9">{{ value || "-" }}</b>
							<Button v-if="value" variant="ghost" size="sm" icon="lucide-copy" :aria-label="`Copy ${label}`" @click="copy(value, label)" />
						</span>
					</div>
					<Button v-if="safeHttps(i.meeting_link)" class="w-full" variant="solid" icon-left="lucide-video" :label="`Join ${i.platform} meeting`" :href="i.meeting_link" />
					<p v-else class="text-p-sm text-ink-gray-5">The meeting link will be shared by email.</p>
				</div>
			</div>
			<h3 class="mt-6 text-lg-semibold text-ink-gray-9">Before the interview</h3>
			<ul class="mt-2 list-disc space-y-1 pl-5 text-p-base text-ink-gray-8">
				<li>Join at your slot and wait in the waiting room until you are admitted.</li>
				<li>Keep the originals of all the documents you uploaded ready for verification.</li>
				<li>The verification takes about five minutes, but stay available online for the whole slot.</li>
				<li>Use the name on your CLAT Admit Card when you join.</li>
			</ul>
		</template>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { Badge, Button } from "frappe-ui";
import { computed } from "vue";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import { portal } from "../stores/portal";
import { fmtDate, interviewTime, safeHttps } from "../../shared/clat/format";
import { notify } from "../../shared/clat/notify";

const s = computed(() => portal.state);
const i = computed(() => s.value.interview);
const rows = computed(() => [["Meeting ID", i.value.meeting_id], ["Passcode", i.value.passcode]]);

async function copy(text, label) {
	try {
		await navigator.clipboard.writeText(text);
		notify.success(`${label} copied.`);
	} catch {
		notify.error("Copying is blocked in this browser. Please select and copy it.");
	}
}
</script>
