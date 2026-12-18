<template>
	<!-- The candidate's tickets, laid out as Helpdesk's customer list: filters, a table, "n of m" -->
	<div>
		<div class="mb-3 flex flex-wrap items-center gap-2">
			<FormControl v-model="search" type="search" class="min-w-0 flex-1 sm:w-64 sm:flex-none" placeholder="Search by ID or subject" aria-label="Search tickets">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</FormControl>
			<FormControl v-model="status" type="select" class="order-last w-full sm:order-none sm:w-52" :options="STATUS_OPTIONS" aria-label="Filter by status" />
			<Button class="sm:order-last sm:ml-auto" icon="lucide-refresh-cw" aria-label="Refresh" :loading="loading" @click="emit('refresh')" />
		</div>

		<template v-if="shown.length">
			<!-- table: tablet and up -->
			<div class="hidden overflow-hidden rounded-6 border border-outline-gray-1 sm:block">
				<table class="w-full table-fixed text-left text-base">
					<thead class="bg-surface-gray-2 text-sm text-ink-gray-5">
						<tr>
							<th scope="col" class="w-20 px-3 py-2 font-normal">ID</th>
							<th scope="col" class="px-3 py-2 font-normal">Subject</th>
							<th scope="col" class="hidden w-44 px-3 py-2 font-normal lg:table-cell">Topic</th>
							<th scope="col" class="w-48 px-3 py-2 font-normal">Status</th>
							<th scope="col" class="w-36 px-3 py-2 font-normal">Last updated</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-outline-gray-1">
						<tr v-for="t in shown" :key="t.name" class="cursor-pointer hover:bg-surface-gray-1" @click="open(t)">
							<td class="px-3 py-2.5 text-ink-gray-6">{{ t.name }}</td>
							<td class="px-3 py-2.5">
								<RouterLink :to="link(t)" class="block truncate font-medium text-ink-gray-9 focus-visible:underline" @click.stop>{{ t.subject }}</RouterLink>
							</td>
							<td class="hidden truncate px-3 py-2.5 text-ink-gray-7 lg:table-cell">{{ t.issue || "-" }}</td>
							<td class="px-3 py-2.5"><TicketStatus :ticket="t" dot /></td>
							<td class="px-3 py-2.5 text-ink-gray-6" :title="fmtDT(t.updated)">{{ timeAgo(t.updated) }}</td>
						</tr>
					</tbody>
				</table>
			</div>
			<!-- cards: phones -->
			<ul class="divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-1 sm:hidden">
				<li v-for="t in shown" :key="t.name">
					<RouterLink :to="link(t)" class="block space-y-1 px-3 py-3 hover:bg-surface-gray-1">
						<p class="break-words font-medium text-ink-gray-9">{{ t.subject }}</p>
						<p class="text-sm text-ink-gray-5">#{{ t.name }}<template v-if="t.issue"> · {{ t.issue }}</template> · {{ timeAgo(t.updated) }}</p>
						<TicketStatus :ticket="t" dot />
					</RouterLink>
				</li>
			</ul>
			<p class="mt-2 text-right text-sm text-ink-gray-5">{{ shown.length }} of {{ tickets.length }}</p>
		</template>

		<div v-else-if="tickets.length" class="rounded-6 border border-dashed border-outline-gray-2 px-3 py-8 text-center">
			<p class="text-p-sm text-ink-gray-5">No tickets match these filters.</p>
			<Button class="mt-3" label="Clear filters" @click="clear" />
		</div>
		<div v-else class="rounded-6 border border-dashed border-outline-gray-2 px-3 py-10 text-center">
			<span class="lucide-inbox mx-auto mb-2 block size-8 text-ink-gray-4" aria-hidden="true" />
			<p class="text-p-sm text-ink-gray-5">You have not raised any tickets yet.</p>
			<Button v-if="canCreate" class="mt-3" variant="solid" icon-left="lucide-plus" label="Raise a ticket" @click="emit('new')" />
		</div>
	</div>
</template>

<script setup>
import { Button, FormControl } from "frappe-ui";
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { fmtDT, timeAgo } from "../../../shared/clat/format";
import TicketStatus from "./TicketStatus.vue";

const props = defineProps({
	tickets: { type: Array, required: true },
	canCreate: { type: Boolean, default: false },
	loading: { type: Boolean, default: false },
});
const emit = defineEmits(["new", "refresh"]);
const router = useRouter();

// status_category values (helpdesk.py _status): Paused = the office waits for the candidate
const STATUS_OPTIONS = [
	{ label: "All statuses", value: "all" },
	{ label: "Open", value: "Open" },
	{ label: "Waiting for your reply", value: "Paused" },
	{ label: "Resolved", value: "Resolved" },
	{ label: "Closed", value: "Closed" },
];
const search = ref("");
const status = ref("all");

const shown = computed(() => {
	const q = search.value.trim().toLowerCase().replace(/^#/, "");
	return props.tickets.filter((t) => {
		if (status.value !== "all" && (t.category || "Open") !== status.value) return false;
		return !q || String(t.name).includes(q) || (t.subject || "").toLowerCase().includes(q);
	});
});

const link = (t) => ({ name: "helpdesk", params: { ticket: String(t.name) } });
const open = (t) => router.push(link(t));
function clear() {
	search.value = "";
	status.value = "all";
}
</script>
