<template>
	<div>
		<PageHeader :title="d ? d.candidate_name : 'Candidate'" :crumbs="[{ label: 'Candidates', to: { name: 'candidates' } }, { label: d ? d.candidate_name : name }]">
			<template #badge><StatusBadge v-if="d" :status="d.status" /></template>
			<template #meta>
				<p v-if="d" class="mt-1 text-sm text-ink-gray-6">
					Admit card <b class="tabular-nums">{{ d.admit_card_number }}</b> · Rank {{ d.clat_rank || "—" }} · {{ d.allotted_category || "—" }} ·
					{{ d.clat_programme }} ·
					<RouterLink v-if="can('rounds')" :to="{ name: 'round', params: { name: d.admission_round } }" class="text-clat-accent hover:underline">{{ d.admission_round }}</RouterLink>
					<template v-else>{{ d.admission_round }}</template>
				</p>
				<p v-if="d" class="mt-0.5 text-xs text-ink-gray-5">{{ d.email }} · {{ d.mobile }}<template v-if="d.stage_since"> · at this stage since {{ fmtDT(d.stage_since) }}</template></p>
				<div v-else-if="!record.error" class="mt-2 space-y-1.5" aria-hidden="true">
					<Skeleton class="h-3.5 w-96 max-w-full" />
					<Skeleton class="h-3 w-64 max-w-full" />
				</div>
			</template>
			<template #actions>
				<Dropdown v-if="d && more.length" :options="more.map((a) => ({ label: a.label, icon: a.icon, theme: a.theme === 'red' ? 'red' : 'gray', onClick: () => start(a) }))" :button="{ label: 'More actions', iconRight: 'lucide-chevron-down' }" />
			</template>
		</PageHeader>

		<div class="space-y-4">
		<ErrorMessage v-if="record.error" :message="record.error" />
		<!-- loading: the same shape RecordEditor shows while the form loads, so nothing jumps -->
		<div v-if="!d && !record.error" class="space-y-4">
			<div class="flex items-center justify-between gap-2 rounded-xl border border-outline-gray-2 bg-surface-base px-3 py-2 shadow-sm" aria-hidden="true">
				<Skeleton class="h-5 w-40" />
				<Skeleton class="h-7 w-20" />
			</div>
			<FormSkeleton carded :tabs="TABS.length" :sections="2" :fields="6" :notes="false" label="Loading the candidate…" />
		</div>
		<template v-else-if="d">
			<div v-if="next.length" class="flex flex-wrap items-center gap-2 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
				<span class="mr-1 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Next step</span>
				<Button v-for="a in next" :key="a.key" :variant="a.variant || 'subtle'" :theme="a.theme || 'gray'" :icon-left="a.icon" :label="a.label" :loading="record.busy === a.method && !a.dialog" @click="start(a)" />
			</div>

			<!-- The page is the candidate's form: documents, application, verification, fees … are its tabs -->
			<RecordEditor
				v-model:tab="formTab"
				record-key="candidates"
				:skeleton-tabs="TABS.length"
				:name="d.name"
				:version="d.modified"
				@saved="record.load()"
				@deleted="router.push({ name: 'candidates' })"
			>
				<!-- Documents tab and the Verification tab's checklist: the document checker (View / Compare / Verify / Return) -->
				<template #field-documents>
					<div class="space-y-4">
						<CorrectionReviewPanel v-if="inCorrectionReview(d) || d.correction_reviews?.length" :record="record" />
						<DocumentsPanel :record="record" :can-write="can('write')" />
					</div>
				</template>
				<!-- Admission tab: the Reporting Day check-in once the fee is paid -->
				<template #section-university_fee_section><FeeDocumentsPanel :doc="d" /></template>
				<!-- Fees tab: the University Fee as a table, as the candidate sees it on the portal -->
				<template #section-body-university_fee_section="{ doc, fields, editable }">
					<UniversityFeeTable :doc="doc" :fields="fields" :editable="editable" @set="(k, v) => (doc[k] = v)" />
				</template>
				<template v-if="d.status === 'Fee Paid' && can('write')" #section-reporting_section><ReportingPanel :record="record" /></template>
			</RecordEditor>
		</template>

		</div>
		<FormDialog
			v-if="active"
			v-model:open="dialogOpen"
			:title="active.dialog.title"
			:message="active.dialog.message"
			:fields="active.dialog.fields"
			:confirm-label="active.dialog.confirmLabel"
			:theme="active.dialog.theme || 'gray'"
			:submit="(v) => record.run(active.method, active.dialog.build(v), active.done)"
		/>
	</div>
</template>

<script setup>
import { inCorrectionReview } from "../utils/correction";
import FeeDocumentsPanel from "../components/candidate/FeeDocumentsPanel.vue";
import UniversityFeeTable from "../components/candidate/UniversityFeeTable.vue";
import { Button, Dropdown, ErrorMessage, Skeleton } from "frappe-ui";
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useTabQuery } from "../composables/useTabQuery";
import { fmtDT } from "../../shared/clat/format";
import CorrectionReviewPanel from "../components/candidate/CorrectionReviewPanel.vue";
import DocumentsPanel from "../components/candidate/DocumentsPanel.vue";
import ReportingPanel from "../components/candidate/ReportingPanel.vue";
import FormDialog from "../components/common/FormDialog.vue";
import FormSkeleton from "../../shared/clat/FormSkeleton.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import RecordEditor from "../components/records/RecordEditor.vue";
import { useCandidate } from "../composables/useCandidate";
import { moreActions, nextActions } from "../config/candidateActions";
import { can, session } from "../stores/session";

const props = defineProps({ name: { type: String, required: true } });
const router = useRouter();
const record = useCandidate(props.name);
const d = computed(() => record.doc);
// Form tab in the URL (?tab=documents …). Older links: edit → Allotment, details → Application Form,
// stage → Verification.
const TABS = ["allotment", "form", "documents", "verification", "fees", "admission", "undertakings", "mails"];
const OLD = { edit: "allotment", details: "form", stage: "verification" };
const route = useRoute();
if (OLD[route.query.tab]) router.replace({ query: { ...route.query, tab: OLD[route.query.tab] === "allotment" ? undefined : OLD[route.query.tab] } });
const urlTab = useTabQuery(TABS, "allotment");
const formTab = computed({ get: () => `${urlTab.value}_tab`, set: (t) => (urlTab.value = t.replace(/_tab$/, "")) });
const caps = computed(() => session.boot.can);
// `me`: the second check is never offered to the person who asked for the corrections
const next = computed(() => nextActions(d.value, { ...caps.value, me: session.boot.user?.name }));
const more = computed(() => moreActions(d.value, caps.value, session.boot.mail_types));

const active = ref(null);
const dialogOpen = ref(false);
function start(a) {
	if (a.tab) return (urlTab.value = a.tab);
	if (!a.dialog) return record.tap(a.method, a.params || {}, a.done);
	active.value = a;
	dialogOpen.value = true;
}
</script>
