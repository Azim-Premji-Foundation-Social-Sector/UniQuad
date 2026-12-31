<template>
	<!-- What needs the candidate's attention now, from the record (the same notices as the mails) -->
	<div class="space-y-3">
		<Alert v-if="closed" theme="red" :title="`Your admission is ${p.status.toLowerCase()}.`" :description="s.closed_reason || undefined" />

		<div v-if="s.deficiency" class="rounded-5 border border-outline-amber-3 bg-surface-amber-1 p-4">
			<div class="flex items-center gap-2 text-base-semibold text-ink-amber-8">
				<span class="lucide-alert-triangle size-4" aria-hidden="true" /> Action needed: documents
			</div>
			<p class="mt-2 whitespace-pre-wrap text-p-base text-ink-gray-8">{{ s.deficiency }}</p>
			<p v-if="s.correction_deadline" class="mt-2 text-p-base text-ink-gray-8">
				<b>Important deadline:</b> upload the corrected documents by {{ fmtDT(s.correction_deadline) }}.
			</p>
			<p class="mt-2 text-p-sm text-ink-gray-6">Upload a corrected copy of each of these in the Documents tab, then use Submit Corrected Documents.</p>
		</div>

		<div v-if="s.interview" class="rounded-5 border border-outline-blue-3 bg-surface-blue-1 p-4">
			<div class="text-base-semibold text-ink-blue-8">Online verification interview</div>
			<dl class="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
				<div v-for="[k, v] in interviewRows" :key="k">
					<dt class="text-xs text-ink-gray-5">{{ k }}</dt>
					<dd class="text-base-medium text-ink-gray-9">{{ v }}</dd>
				</div>
			</dl>
			<Button
				v-if="safeHttps(s.interview.meeting_link)"
				class="mt-3"
				variant="solid"
				icon-left="lucide-video"
				:label="`Join ${s.interview.platform} meeting`"
				:href="s.interview.meeting_link"
			/>
			<p class="mt-2 text-p-sm text-ink-gray-6">Join at your slot with the originals of all uploaded documents and wait in the waiting room.</p>
		</div>

		<Alert v-if="s.corrections_submitted" theme="green" title="Corrections submitted"
			description="Thank you. The Admissions Office will check the documents you re-uploaded and write to you." />
		<Alert v-else-if="p.status === 'Form Submitted'" theme="green" title="Form submitted"
			:description="`Submitted on ${fmtDT(p.form_submitted_on)}. You will receive your interview slot by email.`" />
		<Alert v-if="p.status === 'Provisionally Verified'" theme="green" title="Your documents are provisionally verified."
			description="Pay the Confirmation Fee on the CLAT Consortium portal. Once the Admissions Office has confirmed it, you will be provisionally accepted and the University Fee payment link will be sent to you separately." />
		<Alert v-if="p.status === 'Provisionally Accepted'" theme="green" title="You are provisionally accepted."
			description="Your Consortium Confirmation Fee has been confirmed. The University Fee payment link will be sent to you separately." />
		<Alert v-if="reported" theme="green" :title="`Admission confirmed. You reported on ${fmtDate(s.reporting.reported_on)}.`"
			:description="s.reporting.student ? `Student ID: ${s.reporting.student}` : undefined" />
		<Alert v-else-if="reportingSoon" theme="blue" :title="`Reporting Day: ${fmtDate(s.round.reporting_date)}`"
			:description="`Report at ${s.round.reporting_venue || 'the University'} with at least one parent and the originals of all documents.`" />
		<Alert v-if="deadlinePassed" theme="amber"
			:title="`The form deadline (${fmtDT(s.round.form_deadline)}) has passed. Please write to ${s.links.admissions_email}.`" />
		<p v-if="s.editable && !s.corrections_only && !p.form_submitted_on && s.round.form_deadline" class="text-p-sm text-ink-gray-6">
			Submit the form and documents by {{ fmtDT(s.round.form_deadline) }}.
		</p>
		<Alert v-if="!anything" theme="blue" title="Nothing needs your attention right now." />
	</div>
</template>

<script setup>
import { Alert, Button } from "frappe-ui";
import { computed } from "vue";
import { portal } from "../../stores/portal";
import { fmtDate, fmtDT, interviewTime, safeHttps } from "../../../shared/clat/format";

const s = computed(() => portal.state);
const p = computed(() => portal.state.profile);
const closed = computed(() => (s.value.closed_reason !== null && s.value.closed_reason !== undefined) || ["Withdrawn", "Cancelled", "Rejected"].includes(p.value.status));
const interviewRows = computed(() => {
	const i = s.value.interview;
	return [["Date", fmtDate(i.date)], ["Time", interviewTime(i)], ["Meeting ID", i.meeting_id || "-"], ["Passcode", i.passcode || "-"]];
});
// once the office has recorded the reporting, say so instead of asking them to come to campus
const reported = computed(() => !closed.value && !!s.value.reporting?.reported_on);
const reportingSoon = computed(() => ["Fee Paid", "Admission Confirmed", "Enrolled"].includes(p.value.status) && !!s.value.round.reporting_date);
const deadlinePassed = computed(() => !s.value.editable && ["Allotted", "Form Sent"].includes(p.value.status));
const anything = computed(() =>
	closed.value || s.value.deficiency || s.value.interview || s.value.corrections_submitted || reported.value || reportingSoon.value || deadlinePassed.value
	|| ["Form Submitted", "Provisionally Verified", "Provisionally Accepted"].includes(p.value.status)
	|| (s.value.editable && !p.value.form_submitted_on));
</script>
