<template>
	<SectionCard title="Reporting Day">
		<template v-if="r.reported_on">
			<Alert theme="green" :title="`Admission confirmed. You reported on ${fmtDate(r.reported_on)}.`" :description="confirmedText || undefined" />
			<Alert v-if="r.xii_pending" class="mt-3" theme="amber" title="Your Class XII marksheet is still due: upload it on the Class XII step by the deadline." />
			<p v-if="r.orientation" class="mt-3 text-p-base text-ink-gray-8">Orientation begins on {{ fmtDate(r.orientation) }}. The detailed schedule will be notified separately.</p>
		</template>
		<template v-else>
			<div class="grid gap-4 md:grid-cols-[1fr_1.3fr]">
				<div class="rounded-5 bg-clat-accent-soft p-4">
					<div class="clat-serif text-2xl-semibold text-clat-accent">{{ r.date ? fmtDate(r.date) : "Date to be announced" }}</div>
					<div v-if="r.venue" class="mt-1 text-lg-medium text-ink-gray-9">{{ r.venue }}</div>
					<div class="mt-1 text-sm text-ink-gray-6">Verification of original documents and admission registration</div>
				</div>
				<dl class="space-y-2 rounded-5 border border-outline-gray-1 p-4">
					<div v-for="[k, v] in facts" :key="k" class="flex justify-between gap-3">
						<dt class="text-sm text-ink-gray-5">{{ k }}</dt>
						<dd class="text-right text-base-medium text-ink-gray-9">{{ v }}</dd>
					</div>
				</dl>
			</div>
			<h3 class="mt-6 text-lg-semibold text-ink-gray-9">Bring the originals of</h3>
			<ul class="mt-2 list-disc space-y-1 pl-5 text-p-base text-ink-gray-8">
				<li v-for="item in bring" :key="item">{{ item }}</li>
			</ul>
			<h3 class="mt-5 text-lg-semibold text-ink-gray-9">Also bring</h3>
			<ul class="mt-2 list-disc space-y-1 pl-5 text-p-base text-ink-gray-8">
				<li>One set of self-attested copies of all the documents above</li>
				<li>A government photo ID of the parent or guardian accompanying you</li>
				<li v-if="r.xii_pending">Your Class XII marksheet, if the results are out (it is due by the Class XII deadline)</li>
			</ul>
			<p class="mt-4 text-p-sm text-ink-gray-5">Your admission becomes final only after the originals are verified on this day. Any discrepancy may lead to cancellation of the provisional admission.</p>
		</template>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { Alert } from "frappe-ui";
import { computed } from "vue";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import { portal } from "../stores/portal";
import { fmtDate } from "../../shared/clat/format";

const r = computed(() => portal.state.reporting);
const confirmedText = computed(() => [
	r.value.parent ? `Accompanied by ${r.value.parent}${r.value.relation ? ` (${r.value.relation})` : ""}.` : "",
	r.value.student ? `Student ID: ${r.value.student}` : "",
].filter(Boolean).join(" "));
const facts = computed(() => [
	["Come with", "at least one parent (or your guardian)"],
	["Accommodation", r.value.accommodation],
	...(r.value.orientation ? [["Orientation", fmtDate(r.value.orientation)]] : []),
]);
const bring = computed(() => (r.value.bring?.length ? r.value.bring : ["All the documents you uploaded"]));
</script>
