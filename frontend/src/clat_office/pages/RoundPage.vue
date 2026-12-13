<template>
	<div>
		<PageHeader
			:title="name"
			:subtitle="round.data ? `${round.data.programme_level === 'PG' ? 'LLM' : 'BA LLB'} · CLAT ${round.data.clat_year} · ${round.data.status}` : ''"
			:crumbs="[{ label: 'Rounds', to: { name: 'rounds' } }, { label: name }]"
		>
			<template #actions>
				<Button icon-left="lucide-users" label="Candidates" :route="{ name: 'candidates', query: { round: name } }" />
				<Button icon-left="lucide-file-spreadsheet" label="Master sheet" :href="recordLinks.masterSheet(name)" />
				<Button v-if="can('round_write')" variant="solid" icon-left="lucide-upload" label="Import allotment list" @click="importOpen = true" />
			</template>
		</PageHeader>
		<!-- The round is its form: one row of tabs (kept in the URL); overview, slot tools and verifier
		     workload sit in the tabs they belong to -->
		<RecordEditor v-model:tab="formTab" :key="round.data?.modified" record-key="rounds" :name="name" @saved="refresh" @deleted="onDeleted">
			<template #actions="{ doc, set }">
				<Button icon-left="lucide-calendar-cog" label="Fill dates from D" @click="fillDates(doc, set)" />
			</template>
			<template #field-summary_html>
				<ErrorMessage v-if="summary.error" :message="summary.error" />
				<div v-if="!summary.data" class="grid grid-cols-2 gap-3 md:grid-cols-4"><Skeleton v-for="i in 4" :key="i" class="h-20 rounded-xl" /></div>
				<div v-else class="space-y-4">
					<div class="grid grid-cols-2 gap-3 md:grid-cols-4">
						<KpiCard label="Candidates" icon="lucide-users" :value="summary.data.total" :to="{ name: 'candidates', query: { round: name } }" />
						<KpiCard label="Fee received" icon="lucide-indian-rupee" :value="money(summary.data.fee_paid_amount)" :hint="`${summary.data.fee_paid_count} paid`" />
						<KpiCard label="Fee due" icon="lucide-receipt-indian-rupee" :value="money(summary.data.fee_due_amount)" :hint="`${summary.data.fee_due_count} with the link · ${summary.data.fee_overdue_count} overdue`" :to="{ name: 'candidates', query: { round: name, status: 'Fee Pending' } }" />
						<KpiCard label="Interview slots" icon="lucide-calendar-clock" :value="summary.data.slots.count" :hint="`${summary.data.slots.capacity} seats`" />
					</div>
					<StepsPanel :round="name" :steps="summary.data.steps" :can-write="can('round_write')" @changed="refresh" @slots="urlTab = 'slots'" />
				</div>
			</template>
			<template #field-slots_schedule_html>
				<SlotsPanel v-if="round.data" :round="name" :slots="round.data.interview_slots || []" :can-write="can('round_write')" @changed="refresh" />
			</template>
			<template #field-verifiers_html><VerifiersPanel :round="name" @changed="refresh" /></template>
		</RecordEditor>
		<ImportAllotmentDialog v-model:open="importOpen" :round="name" @done="refresh" />
	</div>
</template>

<script setup>
import { Button, ErrorMessage, Skeleton, toast } from "frappe-ui";
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useTabQuery } from "../composables/useTabQuery";
import { money } from "../../shared/clat/format";
import KpiCard from "../components/common/KpiCard.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import RecordEditor from "../components/records/RecordEditor.vue";
import ImportAllotmentDialog from "../components/round/ImportAllotmentDialog.vue";
import SlotsPanel from "../components/round/SlotsPanel.vue";
import StepsPanel from "../components/round/StepsPanel.vue";
import VerifiersPanel from "../components/round/VerifiersPanel.vue";
import { useAsync } from "../composables/useAsync";
import { officeApi } from "../services/office";
import { recordLinks } from "../services/records";
import { can, loadBoot } from "../stores/session";
import { fillDatesFromD } from "../utils/roundDates";

const props = defineProps({ name: { type: String, required: true } });
const router = useRouter();
const summary = useAsync(() => officeApi.roundSummary(props.name));
const round = useAsync(() => officeApi.round(props.name));
// URL ?tab= ↔ the form's Tab Break (the first tab has none: "_main"); old links (overview, edit) open Details
const TABS = ["details", "schedule", "fees", "slots", "verifiers", "reporting"];
const OLD = { overview: "details", edit: "details" };
const route = useRoute();
if (OLD[route.query.tab]) router.replace({ query: { ...route.query, tab: undefined } });
const urlTab = useTabQuery(TABS, "details");
const formTab = computed({
	get: () => (urlTab.value === "details" ? "_main" : `${urlTab.value}_tab`),
	set: (t) => (urlTab.value = t === "_main" ? "details" : t.replace(/_tab$/, "")),
});
const importOpen = ref(false);

function refresh() {
	summary.reload();
	round.reload();
}
function onDeleted() {
	loadBoot();
	router.push({ name: "rounds" });
}
function fillDates(doc, set) {
	const values = fillDatesFromD(doc);
	if (!values) return toast.error("Set D (list published on) first.");
	set(values);
	toast.success("Dates filled. Check them against the Consortium calendar, then Save.");
}
</script>
