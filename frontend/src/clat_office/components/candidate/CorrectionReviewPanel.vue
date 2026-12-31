<template>
	<!-- Second check of a verifier's correction request: a CLAT Correction Reviewer (not the person who
	     asked) approves or rejects each document. Approved: the candidate is mailed. Rejected: back to
	     the verifier. Every decision stays in the history below (audit trail). -->
	<SectionCard title="Correction review" icon="lucide-shield-check" :description="subtitle">
		<template v-if="inReview">
			<div v-if="!mayReview" class="mb-4 rounded-lg bg-surface-amber-1 px-3 py-2 text-sm text-ink-amber-4">
				{{ isRequester ? "You asked for these corrections: another CLAT Correction Reviewer must check them." : "Waiting for a CLAT Correction Reviewer. Nothing is sent to the candidate before that." }}
			</div>
			<p v-if="doc.deficiency_details" class="mb-3 whitespace-pre-line rounded-lg bg-surface-gray-1 px-3 py-2 text-sm text-ink-gray-7"><span class="font-semibold text-ink-gray-8">Verifier's message:</span>
{{ doc.deficiency_details }}</p>

			<div class="-mx-4 overflow-x-auto sm:-mx-5">
				<table class="w-full min-w-[760px] text-sm">
					<thead class="bg-surface-gray-1 text-left text-xs">
						<tr>
							<th class="px-4 py-2.5 sm:pl-5">Document</th>
							<th class="px-3 py-2.5">Verifier's comment</th>
							<th class="px-3 py-2.5">File</th>
							<th class="px-4 py-2.5 sm:pr-5">Decision</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-outline-gray-1">
						<tr v-for="d in requested" :key="d.name" class="align-top">
							<td class="px-4 py-3 font-medium text-ink-gray-9 sm:pl-5">{{ d.document_type }}</td>
							<td class="max-w-[260px] px-3 py-3 text-ink-gray-7">{{ d.remarks || (d.file ? "—" : "Not uploaded") }}</td>
							<td class="px-3 py-3">
								<a v-if="href(d)" :href="href(d)" target="_blank" rel="noopener" class="text-clat-accent hover:underline">View file</a>
								<span v-else class="text-ink-gray-4">—</span>
							</td>
							<td class="px-4 py-3 sm:pr-5">
								<div v-if="mayReview" class="space-y-2">
									<div class="flex gap-1.5">
										<Button size="sm" icon-left="lucide-check" label="Approve" theme="green" :variant="pick[d.name]?.decision === 'Approved' ? 'solid' : 'subtle'" @click="setDecision(d, 'Approved')" />
										<Button size="sm" icon-left="lucide-undo-2" label="Reject" theme="red" :variant="pick[d.name]?.decision === 'Rejected' ? 'solid' : 'subtle'" @click="setDecision(d, 'Rejected')" />
									</div>
									<FormControl
										v-if="pick[d.name]?.decision === 'Rejected'"
										v-model="pick[d.name].note"
										type="textarea"
										:rows="2"
										placeholder="Why? The verifier sees this (required)"
									/>
								</div>
								<span v-else class="text-xs text-ink-gray-5">Waiting</span>
							</td>
						</tr>
					</tbody>
				</table>
			</div>

			<div v-if="mayReview" class="mt-4 grid gap-3 md:grid-cols-2">
				<FormControl
					v-model="message"
					type="textarea"
					:rows="3"
					label="Message to the candidate (optional)"
					description="Empty: the verifier's message if you approve everything, else the approved documents with their comments."
				/>
				<div class="space-y-3">
					<FormControl v-model="deadline" type="datetime-local" label="Correct by" />
					<FormControl v-model="sendMail" type="checkbox" label="Send the correction mail to the candidate" />
				</div>
			</div>
			<div v-if="mayReview" class="mt-4 flex flex-wrap items-center justify-end gap-3">
				<span class="text-xs text-ink-gray-5">{{ approvedCount }} approved · {{ rejectedCount }} rejected · {{ requested.length - approvedCount - rejectedCount }} open</span>
				<Button variant="solid" icon-left="lucide-shield-check" label="Complete review" :disabled="!ready" :loading="record.busy === 'action_review_corrections'" @click="complete" />
			</div>
		</template>

		<div v-if="history.length" :class="inReview ? 'mt-6' : ''">
			<h4 class="mb-2 text-sm font-semibold text-ink-gray-8">Review history</h4>
			<ul class="divide-y divide-outline-gray-1 rounded-lg border border-outline-gray-2 text-sm">
				<li v-for="h in history" :key="h.name" class="flex flex-wrap items-start justify-between gap-2 px-3 py-2">
					<div class="min-w-0">
						<span class="font-medium text-ink-gray-9">{{ h.document_type }}</span>
						<Badge class="ml-2" :theme="h.decision === 'Approved' ? 'green' : 'red'" :label="h.decision" />
						<p class="mt-0.5 text-xs text-ink-gray-6">Verifier: {{ h.verifier_remarks || "—" }}<template v-if="h.review_note"> · Reviewer: {{ h.review_note }}</template></p>
					</div>
					<span class="text-xs text-ink-gray-5">{{ h.reviewed_by }} · {{ fmtDT(h.reviewed_on) }}<br />asked by {{ h.requested_by || "—" }}</span>
				</li>
			</ul>
		</div>
	</SectionCard>
</template>

<script setup>
import { Badge, Button, dialog, FormControl } from "frappe-ui";
import { computed, reactive, ref, watch } from "vue";
import { fmtDT } from "../../../shared/clat/format";
import { officeLinks } from "../../services/office";
import { can, session } from "../../stores/session";
import SectionCard from "../common/SectionCard.vue";
import { inCorrectionReview } from "../../utils/correction";

const props = defineProps({ record: { type: Object, required: true } }); // useCandidate()
const doc = computed(() => props.record.doc);
const inReview = computed(() => inCorrectionReview(doc.value));
// the person who asked needs a second reviewer, except Administrator / System Manager (admin override)
const isRequester = computed(() => doc.value.correction_requested_by === session.boot?.user?.name && !session.boot?.can?.review_own_corrections);
// UX only: the server checks the programme's reviewer list and "not the person who asked" again
const mayReview = computed(() => inReview.value && !!session.boot?.can?.review_corrections_for?.[doc.value.admission_round] && !isRequester.value);

// same rows as CLATAdmissionCandidate.rows_for_correction
const requested = computed(() =>
	(doc.value.documents || []).filter(
		(d) => ["Not Verified", "Returned for Correction"].includes(d.verification_status) || (d.is_mandatory && !d.file && d.verification_status !== "Not Applicable"),
	),
);
const history = computed(() => [...(doc.value.correction_reviews || [])].sort((a, b) => String(b.reviewed_on).localeCompare(String(a.reviewed_on))));
const subtitle = computed(() =>
	inReview.value
		? `Asked by ${doc.value.correction_requested_by || "—"}${doc.value.correction_requested_on ? ` on ${fmtDT(doc.value.correction_requested_on)}` : ""}. The candidate is mailed only after this check.`
		: "Decisions on earlier correction requests.",
);
const href = (d) => officeLinks.file(d.file);

const pick = reactive({});
const message = ref("");
const deadline = ref("");
const sendMail = ref(true);
watch(
	() => doc.value.modified,
	() => {
		for (const k of Object.keys(pick)) delete pick[k];
		message.value = "";
		deadline.value = (doc.value.correction_deadline || "").replace(" ", "T").slice(0, 16);
	},
	{ immediate: true },
);
function setDecision(d, decision) {
	pick[d.name] = { decision, note: decision === "Rejected" ? pick[d.name]?.note || "" : "" };
}
const approvedCount = computed(() => requested.value.filter((d) => pick[d.name]?.decision === "Approved").length);
const rejectedCount = computed(() => requested.value.filter((d) => pick[d.name]?.decision === "Rejected").length);
const ready = computed(
	() =>
		requested.value.length > 0 &&
		requested.value.every((d) => pick[d.name]?.decision === "Approved" || (pick[d.name]?.decision === "Rejected" && pick[d.name].note.trim())),
);

function complete() {
	const a = approvedCount.value;
	const r = rejectedCount.value;
	dialog.confirm({
		title: "Complete the review?",
		message: [
			a ? `${a} approved: the candidate is asked to correct ${a === 1 ? "it" : "them"}${sendMail.value ? " and gets the correction mail" : " (no mail now)"}.` : "",
			r ? `${r} rejected: back to the verifier as To verify, with your note.` : "",
			"The decisions are saved in the review history and cannot be changed.",
		].filter(Boolean).join(" "),
		confirmLabel: "Complete review",
		onConfirm: () =>
			props.record.run(
				"action_review_corrections",
				{
					decisions: requested.value.map((d) => ({ row: d.name, decision: pick[d.name].decision, note: pick[d.name].note || "" })),
					deficiency_details: message.value.trim() || null,
					correction_deadline: deadline.value || null,
					send_mail: sendMail.value ? 1 : 0,
				},
				"Review saved.",
			),
	});
}
</script>
