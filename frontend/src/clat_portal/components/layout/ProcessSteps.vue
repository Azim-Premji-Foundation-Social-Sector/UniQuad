<template>
	<!-- Admission progress: done steps ticked, the current one highlighted, with the dates that matter -->
	<section v-if="steps" class="rounded-6 border border-outline-gray-1 bg-surface-base p-4 shadow-sm">
		<h3 class="mb-3 text-sm-medium uppercase tracking-wide text-ink-gray-5">Admission progress</h3>
		<ol class="space-y-0">
			<li v-for="(step, i) in steps" :key="step.label" class="relative flex gap-3 pb-4 last:pb-0">
				<span
					v-if="i < steps.length - 1"
					class="absolute left-[13px] top-7 h-[calc(100%-24px)] w-px"
					:class="step.state === 'done' ? 'bg-clat-accent' : 'bg-surface-gray-3'"
					aria-hidden="true"
				/>
				<span
					class="flex size-7 shrink-0 items-center justify-center rounded-full text-sm-semibold"
					:class="dotClass(step.state)"
					aria-hidden="true"
				>
					<span v-if="step.state === 'done'" class="lucide-check size-4" />
					<template v-else>{{ i + 1 }}</template>
				</span>
				<component
					:is="step.tab ? RouterLink : 'div'"
					:to="step.tab ? { name: step.tab } : undefined"
					class="min-w-0 pt-0.5"
					:class="step.tab ? 'rounded-2 hover:underline' : ''"
				>
					<div class="text-base-medium" :class="step.state === 'todo' ? 'text-ink-gray-5' : 'text-ink-gray-9'">{{ step.label }}</div>
					<div class="text-p-sm text-ink-gray-5">{{ step.note }}</div>
				</component>
			</li>
		</ol>
	</section>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import { tabList } from "../../composables/useTabs";
import { portal } from "../../stores/portal";
import { fmtDate, fmtDT, fmtShort, interviewTime } from "../../../shared/clat/format";

const AT = {
	Allotted: 0, "Form Sent": 0, "Form Submitted": 1, "Interview Scheduled": 1, "Returned for Correction": 1,
	"Provisionally Verified": 2, "Provisionally Accepted": 3, "Fee Pending": 3, "Fee Paid": 4, "Admission Confirmed": 5, Enrolled: 5,
};
const DONE_NOTE = { "Online interview": "Completed", "Documents verified": "Provisionally verified" };

const steps = computed(() => {
	const s = portal.state;
	const p = s.profile;
	const at = AT[p.status];
	if (at === undefined) return null;
	const r = s.round;
	const shown = new Set(tabList(s).map((t) => t.key));
	const list = [
		["Application form", p.form_submitted_on ? `Submitted ${fmtDate(p.form_submitted_on)}` : r.form_deadline ? `By ${fmtDT(r.form_deadline)}` : "Fill and upload"],
		["Online interview",
			s.interview
				? `${s.interview.status === "Rescheduled" ? "Rescheduled: " : ""}${fmtShort(s.interview.date)} · ${interviewTime(s.interview)}`
				: p.status === "Returned for Correction" ? "Returned for correction"
				: p.form_submitted_on ? "Slot will be emailed to you" : "Scheduled after you submit the form",
			"interview"],
		["Documents verified", p.status === "Provisionally Verified" ? "Pay the Consortium Confirmation Fee" : "Provisional verification"],
		["University Fee", s.fee?.status === "Paid" ? "Paid" : r.fee_deadline ? `By ${fmtDT(r.fee_deadline)}` : "Payment", "fee"],
		["Reporting", s.reporting?.reported_on ? `Reported ${fmtDate(s.reporting.reported_on)}` : r.reporting_date ? fmtDate(r.reporting_date) : "On campus", "reporting"],
	];
	return list.map(([label, note, tab], i) => ({
		label,
		// a finished step shows its outcome, not the "what happens next" hint
		note: i < at && i > 0 && label !== "University Fee" ? DONE_NOTE[label] || "Done" : note,
		state: i < at ? "done" : i === at ? "now" : "todo",
		tab: tab && shown.has(tab) ? tab : null,
	}));
});

function dotClass(state) {
	if (state === "done") return "bg-clat-accent text-clat-on-accent";
	if (state === "now") return "bg-clat-accent-soft text-clat-accent ring-2 ring-clat-accent";
	return "bg-surface-gray-2 text-ink-gray-5";
}
</script>
