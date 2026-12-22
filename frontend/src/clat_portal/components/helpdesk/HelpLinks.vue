<template>
	<!-- The old Help tab: the public documents for the candidate's programme, the round's links
	     (CLAT Admission Settings) and the office's email -->
	<PublicDocuments :level="level" class="mt-6 border-t border-outline-gray-1 pt-4" />
	<div v-if="links.length || L.admissions_email" class="mt-6 border-t border-outline-gray-1 pt-4">
		<h3 class="mb-2 text-base-semibold text-ink-gray-8">Useful links</h3>
		<ul class="space-y-2">
			<li v-for="[url, text] in links" :key="url">
				<a class="inline-flex items-center gap-1.5 text-p-base text-ink-blue-link hover:underline" :href="url" target="_blank" rel="noopener noreferrer">
					<span class="lucide-external-link size-4" aria-hidden="true" />{{ text }}
				</a>
			</li>
			<li v-if="L.admissions_email" class="inline-flex items-center gap-1.5 text-p-base text-ink-gray-8">
				<span class="lucide-mail size-4 text-ink-gray-5" aria-hidden="true" />
				<span>Or write to <a class="text-ink-blue-link hover:underline" :href="`mailto:${L.admissions_email}`">{{ L.admissions_email }}</a></span>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { portal } from "../../stores/portal";
import PublicDocuments from "../common/PublicDocuments.vue";
import { safeHttp } from "../../../shared/clat/format";

const L = computed(() => portal.state?.links || {});
const level = computed(() => portal.state?.profile?.programme_level || "");
const links = computed(() => [
	[L.value.faq_url, "Admission Notifications and FAQs"],
	[L.value.financial_aid_url, "Financial Aid for students"],
	[L.value.fee_details_url, "Fee details"],
].filter(([url]) => safeHttp(url)));
</script>
