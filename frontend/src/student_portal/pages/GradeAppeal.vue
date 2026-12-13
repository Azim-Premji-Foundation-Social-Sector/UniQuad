<template>
	<div class="space-y-4">
		<PageHeader title="Grade Appeal" description="Request re-evaluation or correction of published results" />
		<PageSkeleton v-if="page.loading && !data" :blocks="['kpi-4', 'steps-3', 'grid2']" what="grade appeals" />
		<LoadError v-else-if="page.error && !data" what="your appeals" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<section class="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="Appeal summary">
				<KpiTile label="Total appeals" icon="lucide-message-square-text" :value="data.counts.total" />
				<KpiTile label="In progress" icon="lucide-hourglass" :value="data.counts.active" />
				<KpiTile label="Resolved" icon="lucide-circle-check" :value="data.counts.resolved" :sub="data.counts.rejected ? `${data.counts.rejected} rejected` : ''" />
				<KpiTile label="Open for appeal" icon="lucide-clipboard-check" :value="data.counts.open_for_appeal" :sub="`published course result${data.counts.open_for_appeal === 1 ? '' : 's'}`" />
			</section>

			<ol class="grid gap-3 md:grid-cols-3">
				<li v-for="(s, i) in STEPS" :key="i" class="sp-card flex items-start gap-3 p-4">
					<span class="flex size-7 shrink-0 items-center justify-center rounded-full bg-sp-accent-soft text-sm font-bold text-sp-accent">{{ i + 1 }}</span>
					<div>
						<div class="text-base-semibold text-ink-gray-9">{{ s.title }}</div>
						<div class="text-p-sm text-ink-gray-6">{{ s.text }}</div>
					</div>
				</li>
			</ol>

			<div class="grid items-start gap-4 lg:grid-cols-2">
				<SectionCard title="Raise an appeal" icon="lucide-file-pen-line">
					<AppealForm
						v-if="data.eligible.length && data.counts.open_for_appeal"
						ref="form"
						:eligible="data.eligible"
						:types="data.appeal_types"
						:min-reason="data.min_reason_chars"
						:max-reason="data.max_reason_chars"
						:max-remarks="data.max_remarks_chars"
						:submitting="submitting"
						@submit="submit"
					/>
					<EmptyState
						v-else-if="data.eligible.length"
						compact
						icon="lucide-hourglass"
						title="All your results are under appeal"
						description="You already have an open appeal of every type for each published result. Track them in My Appeals."
					/>
					<EmptyState v-else compact icon="lucide-lock" title="No results open for appeal" description="Appeals open once your results are officially published. Check Grades for updates.">
						<template v-if="session.menu.results" #action><Button icon-left="lucide-clipboard-check" label="Go to Grades" :route="{ name: 'results' }" /></template>
					</EmptyState>
				</SectionCard>

				<SectionCard title="My appeals" icon="lucide-history">
					<AppealList :appeals="data.appeals" />
				</SectionCard>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, toast } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import KpiTile from "../components/common/KpiTile.vue";
import SectionCard from "../components/common/SectionCard.vue";
import AppealForm from "../components/exams/AppealForm.vue";
import AppealList from "../components/exams/AppealList.vue";
import { examsApi } from "../services/exams";
import { session } from "../stores/session";
import { errorMessage } from "../utils/notify";

const STEPS = [
	{ title: "Choose a published result", text: "Only results that have been officially published can be appealed." },
	{ title: "Explain what's wrong", text: "Pick the appeal type and give a clear reason. One open appeal per type per course." },
	{ title: "Track the outcome", text: "The Examination Office usually resolves appeals within 5–10 working days." },
];

const page = examsApi.gradeAppeals();
const data = computed(() => page.data);
const form = ref(null);
const submitting = ref(false);

async function submit(values) {
	submitting.value = true;
	try {
		const res = await examsApi.submitAppeal(values);
		toast.success(`Appeal submitted${res?.name ? ` — reference ${res.name}` : ""}.`);
		form.value?.reset();
		page.reload();
	} catch (err) {
		form.value?.setError(errorMessage(err, "Submission failed. Please try again."));
	} finally {
		submitting.value = false;
	}
}
</script>
