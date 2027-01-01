<template>
	<!-- /clat-office/helpdesk: the CLAT tickets candidates raise on the portal (HD Tickets of the CLAT Admission
	     ticket type). The list comes through frappe.get_list, so Helpdesk's own rules decide which tickets
	     a user sees (an agent: their teams'). Replies, assignment and SLA stay in the Helpdesk app.
	     CLAT admins can tick tickets to edit a field or delete them. -->
	<div>
		<PageHeader title="Helpdesk" subtitle="Candidates' questions from the CLAT portal. Open a ticket to reply in the Helpdesk app.">
			<template #actions>
				<Button icon="lucide-refresh-cw" aria-label="Refresh" :loading="list.loading" @click="list.reload()" />
				<Button variant="solid" icon-left="lucide-external-link" label="Open Helpdesk" :href="HELPDESK" />
			</template>
		</PageHeader>

		<div class="space-y-4">
			<UnderlineTabs v-model="tab" :options="tabs" />
			<div class="flex flex-wrap items-center gap-3">
				<FormControl v-model="search" class="w-full sm:w-80" type="search" placeholder="Search ID, subject, candidate…" aria-label="Search tickets" :debounce="300">
					<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
				</FormControl>
				<Button v-if="filterFields.length" icon-left="lucide-filter" :label="customRows.length ? `Custom filters (${customRows.length})` : 'Custom filter'" @click="customOpen = true" />
				<Button v-if="search || customRows.length" variant="ghost" icon-left="lucide-x" label="Clear filters" @click="clearFilters" />
			</div>

			<ErrorMessage v-if="list.error" :message="list.error" />
			<div class="overflow-x-auto rounded-xl border border-outline-gray-2 bg-surface-base shadow-sm">
				<div v-if="selected.length" class="sticky left-0 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-outline-gray-1 bg-clat-accent-soft px-4 py-2.5">
					<div class="flex items-center gap-4">
						<span class="text-sm font-bold text-clat-accent" aria-live="polite">{{ selected.length }} selected</span>
						<Button variant="ghost" label="Clear selection" @click="selected = []" />
					</div>
					<BulkBar :api="bulkApi" :meta="actions" :names="selected" @done="afterBulk" />
				</div>
				<table class="w-full min-w-[760px] text-sm">
					<thead class="bg-surface-gray-1 text-left text-xs text-ink-gray-5">
						<tr>
							<th v-if="canSelect" class="w-10 px-4 py-2.5"><input type="checkbox" :checked="allTicked" :indeterminate="!allTicked && rows.some(isTicked)" :disabled="!rows.length" aria-label="Select all on this page" @change="tickAll" /></th>
							<th scope="col" class="w-20 px-3 py-2.5 font-normal">ID</th>
							<th scope="col" class="px-3 py-2.5 font-normal">Subject</th>
							<th scope="col" class="px-3 py-2.5 font-normal">Candidate</th>
							<th scope="col" class="px-3 py-2.5 font-normal">Status</th>
							<th scope="col" class="px-3 py-2.5 font-normal">Assigned to</th>
							<th scope="col" class="px-3 py-2.5 text-right font-normal">Last updated</th>
						</tr>
					</thead>
					<tbody>
						<tr v-if="!list.data && !list.error"><td :colspan="canSelect ? 7 : 6" class="p-3"><Skeleton class="h-24 w-full" /></td></tr>
						<tr v-for="r in rows" :key="r.name" class="cursor-pointer border-t border-outline-gray-1" :class="isTicked(r) ? 'bg-clat-accent-soft' : 'hover:bg-surface-gray-1'" @click="openTicket($event, r)">
							<td v-if="canSelect" class="p-0"><label class="flex cursor-pointer items-center px-4 py-2.5"><input v-model="selected" type="checkbox" :value="r.name" :aria-label="`Select ticket ${r.name}`" /></label></td>
							<td class="px-3 py-2.5 text-ink-gray-6">
								<a :href="ticketUrl(r)" target="_blank" rel="noopener" class="hover:underline">{{ r.name }}</a>
							</td>
							<td class="max-w-[340px] px-3 py-2.5">
								<a :href="ticketUrl(r)" target="_blank" rel="noopener" class="block truncate font-medium text-ink-gray-9 hover:underline" :title="`Open #${r.name} in Helpdesk`">{{ r.subject }}</a>
								<div class="truncate text-xs text-ink-gray-5">{{ [r.issue, r.team].filter(Boolean).join(" · ") }}</div>
							</td>
							<td class="max-w-[220px] px-3 py-2.5">
								<RouterLink v-if="r.candidate" :to="{ name: 'candidate', params: { name: r.candidate } }" class="block truncate text-clat-accent hover:underline">{{ r.candidate_name || r.candidate }}</RouterLink>
								<div v-else class="truncate text-ink-gray-8">{{ r.candidate_name || r.raised_by }}</div>
								<div class="truncate text-xs text-ink-gray-5">{{ r.admit_card_number || r.raised_by }}</div>
							</td>
							<td class="px-3 py-2.5"><Badge :label="r.label" :theme="THEMES[r.category] || 'blue'" variant="subtle" /></td>
							<td class="max-w-[180px] truncate px-3 py-2.5 text-ink-gray-7">{{ r.assigned.join(", ") || "-" }}</td>
							<td class="whitespace-nowrap px-3 py-2.5 text-right text-xs text-ink-gray-5" :title="fmtDT(r.updated)">{{ timeAgo(r.updated) }}</td>
						</tr>
						<tr v-if="list.data && !rows.length">
							<td :colspan="canSelect ? 7 : 6" class="px-3 py-12 text-center text-p-sm text-ink-gray-4">{{ search || customRows.length ? "No tickets match these filters." : EMPTY[tab] }}</td>
						</tr>
					</tbody>
				</table>
			</div>
			<div v-if="list.data" class="flex items-center justify-between text-sm text-ink-gray-5">
				<span>{{ rows.length ? `${start + 1}–${start + rows.length} of ${list.data.counts[tab]}` : "" }}</span>
				<div class="flex gap-2">
					<Button :disabled="!start || list.loading" icon-left="lucide-chevron-left" label="Previous" @click="page(-1)" />
					<Button :disabled="!list.data.has_more || list.loading" icon-right="lucide-chevron-right" label="Next" @click="page(1)" />
				</div>
			</div>
		</div>
		<CustomFilterDialog v-model:open="customOpen" v-model:rows="customRows" :fields="filterFields" />
	</div>
</template>

<script setup>
import { Badge, Button, ErrorMessage, FormControl, Skeleton } from "frappe-ui";
import { computed, ref, watch } from "vue";
import UnderlineTabs from "../components/common/UnderlineTabs.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import BulkBar from "../components/records/BulkBar.vue";
import CustomFilterDialog from "../components/records/CustomFilterDialog.vue";
import { buildCustomFilters } from "../utils/listFilters";
import { useAsync } from "../composables/useAsync";
import { useTabQuery } from "../composables/useTabQuery";
import { officeApi } from "../services/office";
import { fmtDT, timeAgo } from "../../shared/clat/format";

const HELPDESK = "/helpdesk/tickets";
// helpdesk.py OFFICE_TABS / _status categories (Paused: the office asked, the candidate has to answer)
const THEMES = { Paused: "amber", Resolved: "green", Closed: "gray" };
const EMPTY = {
	open: "No open tickets.",
	waiting: "No tickets waiting on a candidate.",
	resolved: "No resolved tickets.",
	closed: "No closed tickets.",
	all: "No CLAT tickets yet.",
};

const tab = useTabQuery(["open", "waiting", "resolved", "closed", "all"], "open");
const search = ref("");
const start = ref(0);
// Custom filter (as Desk's Filter button): any HD Ticket field the user can read (server's list)
const filterFields = ref([]);
const customRows = ref([]);
const customOpen = ref(false);
officeApi.ticketFilterFields().then((f) => (filterFields.value = f || [])).catch(() => {});
const list = useAsync(() => officeApi.tickets(tab.value, search.value, start.value, buildCustomFilters(filterFields.value, customRows.value)), {
	cacheKey: () => `tickets:${JSON.stringify([tab.value, search.value, start.value, customRows.value])}`,
});
function clearFilters() {
	search.value = "";
	customRows.value = [];
}
const rows = computed(() => list.data?.rows || []);

// ticked tickets, kept across pages; what may be done with them comes from the server
const selected = ref([]);
const actions = ref({ can: {}, fields: [] });
officeApi.ticketActions().then((a) => a && (actions.value = a)).catch(() => {}); // no tick boxes then
const canSelect = computed(() => !!(actions.value.can.bulk_edit || actions.value.can.delete));
const bulkApi = { update: officeApi.updateTickets, remove: officeApi.deleteTickets };
const isTicked = (r) => selected.value.includes(r.name);
const allTicked = computed(() => rows.value.length > 0 && rows.value.every(isTicked));
function tickAll() {
	const names = rows.value.map((r) => r.name);
	selected.value = allTicked.value ? selected.value.filter((n) => !names.includes(n)) : [...new Set([...selected.value, ...names])];
}
function afterBulk() {
	selected.value = [];
	start.value = 0; // the page may have emptied
	list.reload();
}

const tabs = computed(() => {
	const c = list.data?.counts || {};
	return [
		{ value: "open", label: "Open", count: c.open },
		{ value: "waiting", label: "Waiting on candidate", count: c.waiting },
		{ value: "resolved", label: "Resolved" },
		{ value: "closed", label: "Closed" },
		{ value: "all", label: "All" },
	];
});

// a new tab or search starts at the first page
watch([tab, search, customRows], () => {
	selected.value = [];
	start.value = 0;
	list.reload();
});
function page(step) {
	start.value = Math.max(0, start.value + step * (list.data?.page_length || 50));
	list.reload();
}
const ticketUrl = (r) => `${HELPDESK}/${encodeURIComponent(r.name)}`;
// a click anywhere on the row opens the ticket in a new tab, as its links do; the row's own links and
// tick box keep their click, and selecting text does not open it
function openTicket(e, r) {
	if (e.target.closest("a, button, input, label") || window.getSelection()?.toString()) return;
	window.open(ticketUrl(r), "_blank", "noopener");
}
</script>
