<template>
	<div class="space-y-4">
		<PageHeader title="Fee Certificate" />

		<PageSkeleton v-if="page.loading && !data" :blocks="['form-4']" what="fee certificates" />
		<LoadError v-else-if="page.error && !data" what="fee certificates" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<div v-if="!data.purposes.length" class="sp-card">
				<EmptyState icon="lucide-info" title="Fee certificates are not available right now." description="Please contact the Accounts Office." />
			</div>
			<div v-else-if="!data.academic_years.length" class="sp-card">
				<EmptyState icon="lucide-info" title="No academic year is set up yet." description="Please contact the Accounts Office." />
			</div>

			<SectionCard v-else title="Download a Certificate" icon="lucide-download">
				<div class="max-w-sm">
					<Select v-model="academicYearValue" :options="data.academic_years" label="Academic Year" required />
				</div>
				<div class="mt-4 grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr))]">
					<article v-for="p in data.purposes" :key="p.purpose" class="flex flex-col gap-2 rounded-5 border border-sp-border p-4">
						<span class="flex size-11 items-center justify-center rounded-4 bg-sp-accent-soft text-sp-accent">
							<span :class="[ICONS[p.certificate_type] || 'lucide-receipt-indian-rupee', 'size-6']" aria-hidden="true" />
						</span>
						<h3 class="text-base-semibold text-ink-gray-9">{{ p.purpose }}</h3>
						<p class="flex-1 text-p-sm text-ink-gray-6">{{ p.description }}</p>
						<p v-if="p.locked" class="flex items-start gap-1.5 rounded-4 bg-sp-warning-soft px-2.5 py-2 text-xs text-sp-warning">
							<span class="lucide-lock mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
							<span>Available once your fees are fully paid. Outstanding: <strong>{{ data.outstanding_fmt }}</strong></span>
						</p>
						<Button
							class="sp-btn-brand self-start"
							:class="{ 'opacity-50': p.locked }"
							variant="solid"
							size="lg"
							icon-left="lucide-download"
							label="Download PDF"
							:disabled="p.locked || (!!busy && busy !== p.purpose)"
							:loading="busy === p.purpose"
							@click="download(p.purpose)"
						/>
					</article>
				</div>
			</SectionCard>
		</template>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, Select } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import SectionCard from "../components/common/SectionCard.vue";
import EmptyState from "../components/common/EmptyState.vue";
import { certificateApi, feesApi } from "../services/fees";
import { notify } from "../utils/notify";

const ICONS = {
	"Single Year Fee Receipt": "lucide-receipt",
	"Multi Year Fee Structure": "lucide-landmark",
};

const page = feesApi.certificatePage();
const data = computed(() => page.data);
const academicYearValue = ref("");
watch(data, (d) => {
	if (d && !academicYearValue.value) academicYearValue.value = d.default_academic_year || d.academic_years[0]?.value || "";
}, { immediate: true });

const busy = ref("");
async function download(purpose) {
	if (!academicYearValue.value) {
		notify.error("Please select an Academic Year.");
		return;
	}
	// Open the tab now, inside the click: browsers block window.open after an await.
	const tab = window.open("", "_blank");
	busy.value = purpose;
	try {
		const name = await certificateApi.generate(purpose, academicYearValue.value);
		const url = certificateApi.downloadUrl(name);
		if (tab) tab.location.href = url;
		else window.location.href = url; // pop-ups blocked: open in this tab instead
	} catch (err) {
		tab?.close();
		notify.error(err);
	} finally {
		busy.value = "";
	}
}
</script>
