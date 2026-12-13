<template>
	<!-- Placements: counts, an offer, the student's placement profile, open opportunities (Apply)
	     and their applications. Apply uses the resume on the placement profile. -->
	<div class="space-y-4">
		<PageHeader title="Placement Portal" description="Explore opportunities, track applications, and manage your placement profile." />
		<PageSkeleton v-if="page.loading && !data" :blocks="['kpi-3', 'list-4', 'list-3']" what="placements" />
		<LoadError v-else-if="page.error && !data" what="placements" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<section class="grid grid-cols-2 gap-2.5 sm:gap-3.5 lg:grid-cols-3" aria-label="Placement summary">
				<KpiTile label="Open" icon="lucide-briefcase" :value="data.counts.open" sub="Opportunities" />
				<KpiTile label="Applied" icon="lucide-send" :value="data.counts.applied" />
				<KpiTile label="Shortlisted" icon="lucide-star" :value="data.counts.shortlisted" />
			</section>

			<div v-if="data.offer" class="sp-card flex flex-wrap items-center gap-4 border-sp-success bg-sp-success-soft px-4 py-4" role="status">
				<span class="lucide-party-popper size-9 shrink-0 text-sp-success" aria-hidden="true" />
				<div class="min-w-0">
					<div class="text-base-bold text-ink-gray-9">Placement Offer Received!</div>
					<div class="mt-0.5 break-words text-sm text-ink-gray-7">
						{{ data.offer.role || "Role" }}<template v-if="data.offer.compensation"> · {{ data.offer.compensation }}</template>
					</div>
					<StatusBadge class="mt-1.5" :status="data.offer.status" />
				</div>
			</div>

			<SectionCard title="My Placement Profile" icon="lucide-id-card">
				<div v-if="data.profile" class="flex flex-wrap items-start gap-6">
					<ul class="min-w-[180px] flex-1 space-y-2 text-sm text-ink-gray-7">
						<li class="flex items-center gap-2"><span class="lucide-graduation-cap size-4 text-ink-gray-5" aria-hidden="true" />CGPA: <strong class="text-ink-gray-9">{{ data.profile.cgpa ?? "—" }}</strong></li>
						<li class="flex items-center gap-2"><span class="lucide-briefcase-business size-4 text-ink-gray-5" aria-hidden="true" />Internships: <strong class="text-ink-gray-9">{{ data.profile.internships }}</strong></li>
						<li v-if="data.profile.linkedin_url" class="flex items-center gap-2">
							<span class="lucide-link size-4 text-ink-gray-5" aria-hidden="true" />
							<a :href="data.profile.linkedin_url" target="_blank" rel="noopener noreferrer" class="font-medium text-sp-accent underline-offset-2 hover:underline">LinkedIn Profile</a>
						</li>
					</ul>
					<div class="flex flex-col items-start gap-2.5">
						<StatusBadge :status="data.profile.status" size="md" />
						<Button v-if="data.profile.resume" :href="data.profile.resume" icon-left="lucide-download" label="My Resume" />
					</div>
				</div>
				<EmptyState v-else compact icon="lucide-user-x" title="No placement profile found" description="Contact the Placement Cell to set up your profile." />
			</SectionCard>

			<PlacementOpportunities :rows="data.opportunities" :open-count="data.counts.open" :applying="applying" @apply="apply" />
			<PlacementApplications :rows="data.applications" />
		</template>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, dialog } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import KpiTile from "../components/common/KpiTile.vue";
import SectionCard from "../components/common/SectionCard.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import PlacementOpportunities from "../components/services/PlacementOpportunities.vue";
import PlacementApplications from "../components/services/PlacementApplications.vue";
import { servicesApi } from "../services/services";
import { errorMessage, notify } from "../utils/notify";

const page = servicesApi.placement();
const data = computed(() => page.data);
const applying = ref("");

function apply(opp) {
	dialog.confirm({
		title: "Apply for this opportunity?",
		message: `Your application to ${opp.company_name} (${opp.type}) will be sent with the resume on your placement profile.`,
		confirmLabel: "Apply",
		onConfirm: async () => {
			applying.value = opp.name;
			try {
				await servicesApi.applyForOpportunity(opp.name);
				notify.success("Application submitted");
				page.reload();
			} catch (err) {
				throw new Error(errorMessage(err, "Couldn't submit your application. Please try again."));
			} finally {
				applying.value = "";
			}
		},
	});
}
</script>
