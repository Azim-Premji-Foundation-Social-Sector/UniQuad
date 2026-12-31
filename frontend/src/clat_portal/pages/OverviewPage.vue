<template>
	<SectionCard title="Overview" :description="`Status: ${portal.state.profile.status}`">
		<OverviewAlerts />
		<template v-if="next" #actions>
			<Button variant="solid" icon-right="lucide-arrow-right" :label="next.label" :route="{ name: next.tab }" />
		</template>
	</SectionCard>
	<!-- a div, not a section: the layout's "last card grows" rule leaves it its own height -->
	<QuickLinks />
	<ProcessSteps class="mt-4 lg:hidden" />
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed } from "vue";
import OverviewAlerts from "../components/common/OverviewAlerts.vue";
import SectionCard from "../components/common/SectionCard.vue";
import ProcessSteps from "../components/layout/ProcessSteps.vue";
import QuickLinks from "../components/overview/QuickLinks.vue";
import { portal } from "../stores/portal";

const next = computed(() => {
	const s = portal.state;
	if (s.corrections_only) return { tab: "documents", label: "Go to the documents to fix" };
	if (s.editable && !s.profile.form_submitted_on) return { tab: "form", label: "Fill the application form" };
	if (s.fee?.can_pay) return { tab: "fee", label: "Pay the University Fee" };
	return null;
});
</script>
