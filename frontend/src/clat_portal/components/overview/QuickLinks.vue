<template>
	<!-- Overview → Quick links: the candidate's programme pages on the NLSIU website and financial aid,
	     as cards that open the page in a new tab. Links come from the candidate's CLAT Programme and
	     CLAT Admission Settings; a card without a link is not shown, except the financial aid form,
	     which says it opens soon until the office sets it. -->
	<div v-if="groups.length" class="mt-4 space-y-5">
		<section v-for="g in groups" :key="g.title" :aria-labelledby="`ql-${g.key}`">
			<h2 :id="`ql-${g.key}`" class="clat-serif mb-2 text-lg-semibold text-ink-gray-9">{{ g.title }}</h2>
			<ul class="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
				<li v-for="c in g.cards" :key="c.key" class="flex">
					<a
						v-if="c.url"
						:href="c.url"
						target="_blank"
						rel="noopener noreferrer"
						class="clat-press group flex w-full items-start gap-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4 shadow-sm transition hover:border-outline-gray-3 hover:shadow focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-clat-accent"
					>
						<span class="grid size-10 shrink-0 place-items-center rounded-full bg-clat-accent-soft text-clat-accent">
							<span :class="[c.icon, 'size-5']" aria-hidden="true" />
						</span>
						<span class="min-w-0 flex-1">
							<span class="flex items-center gap-1.5 text-base-semibold text-ink-gray-9">
								{{ c.title }}
								<span class="lucide-arrow-up-right size-4 shrink-0 text-ink-gray-5 transition group-hover:text-clat-accent" aria-hidden="true" />
								<span class="sr-only">(opens in a new tab)</span>
							</span>
							<span class="mt-1 block text-p-sm text-ink-gray-6">{{ c.text }}</span>
						</span>
					</a>
					<div v-else class="flex w-full items-start gap-3 rounded-6 border border-dashed border-outline-gray-2 bg-surface-gray-1 p-4">
						<span class="grid size-10 shrink-0 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-5">
							<span :class="[c.icon, 'size-5']" aria-hidden="true" />
						</span>
						<span class="min-w-0 flex-1">
							<span class="flex flex-wrap items-center gap-2 text-base-semibold text-ink-gray-7">
								{{ c.title }}
								<span class="rounded-full bg-surface-gray-3 px-2 py-0.5 text-xs-medium text-ink-gray-6">Opens soon</span>
							</span>
							<span class="mt-1 block text-p-sm text-ink-gray-5">{{ c.soon }}</span>
						</span>
					</div>
				</li>
			</ul>
		</section>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { portal } from "../../stores/portal";
import { safeHttp } from "../../../shared/clat/format";

const Q = computed(() => portal.state?.quick_links || {});
const link = (u) => (safeHttp(u) ? u : "");

const groups = computed(() => {
	const q = Q.value;
	const programme = q.programme_name ? `${q.programme_name} Programme` : "Programme";
	const own = [
		{
			key: "admission",
			icon: "lucide-megaphone",
			title: "Admission notifications",
			text: `${programme} admission notifications, FAQs on admission documents and University housing for incoming students.`,
			url: link(q.admission_info_url),
		},
		{
			key: "fees",
			icon: "lucide-indian-rupee",
			title: "Fee notifications",
			text: "The applicable fee, in the Fees tab of the programme page. A component-wise breakdown will be shared here once it is approved.",
			url: link(q.fee_details_url),
		},
	].filter((c) => c.url);
	const aid = [
		{
			key: "aid-form",
			icon: "lucide-file-pen-line",
			title: "Financial aid application form",
			text: "Apply for financial aid. Use the email address registered with CLAT.",
			soon: "The application form is being finalised. It will be available here.",
			url: link(q.aid_form_url),
			always: true,
		},
		{
			key: "aid-policy",
			icon: "lucide-scale",
			title: "Financial Aid Policy",
			text: "NLSIU's Financial Aid Policy for students.",
			url: link(q.aid_policy_url),
		},
		{
			key: "aid-faq",
			icon: "lucide-circle-help",
			title: "Financial aid FAQs",
			text: "Frequently asked questions on University financial aid.",
			url: link(q.aid_faq_url),
		},
	].filter((c) => c.url || c.always);
	return [
		{ key: "programme", title: "Your programme", cards: own },
		{ key: "aid", title: "Financial aid", cards: aid },
	].filter((g) => g.cards.length);
});
</script>
