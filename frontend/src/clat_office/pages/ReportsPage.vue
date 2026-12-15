<template>
	<!-- /clat-office/reports: the Reports module. Lists the reports the user may run (office.get_boot →
	     reports, from Frappe's report permissions), grouped as in config/sections.js REPORTS. -->
	<div>
		<PageHeader title="Reports" subtitle="Fee and admission reports. Open one, choose the filters and run it; every report exports to CSV." />
		<div v-if="!groups.length" class="rounded-xl border border-dashed border-outline-gray-2 bg-surface-base px-4 py-12 text-center text-p-sm text-ink-gray-5">
			You don't have access to any report.
		</div>
		<section v-for="g in groups" :key="g.name" class="mb-6">
			<h2 class="mb-2 text-sm font-semibold text-ink-gray-8">{{ g.name }}</h2>
			<div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
				<RouterLink
					v-for="r in g.reports"
					:key="r.slug"
					:to="{ name: 'report', params: { slug: r.slug } }"
					class="group flex gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm outline-none transition hover:border-outline-gray-3 hover:shadow focus-visible:ring-2 focus-visible:ring-clat-accent/40"
				>
					<span class="flex size-10 shrink-0 items-center justify-center rounded-lg bg-clat-accent-soft text-clat-accent">
						<span :class="[r.icon, 'size-5']" aria-hidden="true" />
					</span>
					<span class="min-w-0">
						<span class="flex items-center gap-1 font-semibold text-ink-gray-9">
							{{ r.label }}
							<span class="lucide-arrow-right size-4 text-ink-gray-4 transition group-hover:translate-x-0.5" aria-hidden="true" />
						</span>
						<span class="mt-0.5 block text-p-sm text-ink-gray-6">{{ r.description }}</span>
					</span>
				</RouterLink>
			</div>
		</section>
	</div>
</template>

<script setup>
import { computed } from "vue";
import PageHeader from "../components/layout/PageHeader.vue";
import { REPORTS } from "../config/sections";
import { session } from "../stores/session";

const groups = computed(() => {
	const allowed = REPORTS.filter((r) => (session.boot.reports || []).includes(r.name));
	const names = [...new Set(allowed.map((r) => r.group))];
	return names.map((name) => ({ name, reports: allowed.filter((r) => r.group === name) }));
});
</script>
