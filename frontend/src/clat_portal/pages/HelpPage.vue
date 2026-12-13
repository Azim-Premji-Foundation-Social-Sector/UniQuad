<template>
	<SectionCard title="Help">
		<ul v-if="links.length || L.admissions_email" class="space-y-2">
			<li v-for="[url, text] in links" :key="url">
				<a class="inline-flex items-center gap-1.5 text-ink-blue-link hover:underline" :href="url" target="_blank" rel="noopener noreferrer">
					<span class="lucide-external-link size-4" aria-hidden="true" />{{ text }}
				</a>
			</li>
			<li v-if="L.admissions_email" class="text-p-base text-ink-gray-8">
				Write to <a class="text-ink-blue-link hover:underline" :href="`mailto:${L.admissions_email}`">{{ L.admissions_email }}</a>
			</li>
		</ul>
		<p v-else class="px-3 py-10 text-center text-p-sm text-ink-gray-4">No help links have been set up yet.</p>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { computed } from "vue";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import { portal } from "../stores/portal";
import { safeHttp } from "../../shared/clat/format";

const L = computed(() => portal.state.links);
const links = computed(() => [
	[L.value.faq_url, "Counselling FAQ"],
	[L.value.fee_details_url, "Fee details"],
	[L.value.pm_vidyalaxmi_url, "PM Vidyalaxmi education loan"],
].filter(([url]) => safeHttp(url)));
</script>
