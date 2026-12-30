<template>
	<!-- Every planned session with its status and reason, filtered by tabs. -->
	<div class="flex flex-col gap-3">
		<TabButtons v-model="filter" :options="tabs" class="self-start" />
		<div
			v-if="!rows.length"
			class="rounded-4 border border-dashed border-outline-gray-2 px-4 py-6 text-center text-p-sm text-ink-gray-6"
			role="status"
		>
			No sessions match this filter.
		</div>
		<div v-else class="max-h-96 overflow-auto rounded-5 border border-outline-gray-2">
			<table class="w-full min-w-[48rem] text-left text-p-sm">
				<thead class="sticky top-0 z-[1] bg-surface-gray-1 text-ink-gray-6">
					<tr>
						<th scope="col" class="px-3 py-2 font-medium">Date</th>
						<th scope="col" class="px-3 py-2 font-medium">Time</th>
						<th v-if="showClass" scope="col" class="px-3 py-2 font-medium">Class</th>
						<th scope="col" class="px-3 py-2 font-medium">Venue</th>
						<th scope="col" class="px-3 py-2 font-medium">Status</th>
						<th scope="col" class="px-3 py-2 font-medium">Reason</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="(s, i) in rows" :key="i" class="align-top">
						<td class="whitespace-nowrap px-3 py-2">
							<div class="font-medium text-ink-gray-9">{{ formatDate(s.date) }}</div>
							<div class="text-ink-gray-5">{{ s.weekday }}</div>
						</td>
						<td class="whitespace-nowrap px-3 py-2 tabular-nums text-ink-gray-8">{{ time12(s.from_time) }} – {{ time12(s.to_time) }}</td>
						<td v-if="showClass" class="px-3 py-2">
							<div class="text-ink-gray-9">{{ s.course }}</div>
							<div class="text-ink-gray-5">{{ s.class_name }}</div>
						</td>
						<td class="px-3 py-2 text-ink-gray-8">{{ s.venue || "–" }}</td>
						<td class="px-3 py-2">
							<Badge v-bind="STATUS[s.status] || { label: s.status, theme: 'gray' }" size="sm" />
						</td>
						<td class="px-3 py-2 text-ink-gray-7">
							<div>{{ s.reason || "–" }}</div>
							<!-- What the session overlaps, so it can be found and opened -->
							<ul v-if="s.conflicts?.length" class="mt-1.5 flex flex-col gap-1.5">
								<li
									v-for="c in s.conflicts"
									:key="c.name"
									class="rounded-4 border border-outline-gray-2 bg-surface-gray-1 px-2.5 py-1.5"
								>
									<div class="flex items-start justify-between gap-2">
										<span class="min-w-0 font-medium text-ink-gray-9">{{ c.course || c.name }}</span>
										<a
											:href="formLink(c.doctype, c.name)"
											target="_blank"
											rel="noopener"
											class="inline-flex shrink-0 items-center gap-0.5 font-medium text-ink-blue-7 underline-offset-2 hover:underline"
											:aria-label="`Open ${c.doctype} ${c.name} in a new tab`"
										>
											{{ c.name }}<span class="lucide-external-link size-3" aria-hidden="true" />
										</a>
									</div>
									<dl class="mt-0.5 flex flex-wrap gap-x-3 gap-y-0.5 text-ink-gray-6">
										<div v-if="c.from_time" class="flex gap-1">
											<dt class="sr-only">Time</dt>
											<dd class="tabular-nums">{{ time12(c.from_time) }} – {{ time12(c.to_time) }}</dd>
										</div>
										<div v-if="c.class_name" class="flex gap-1">
											<dt class="text-ink-gray-5">Class</dt>
											<dd>{{ c.class_name }}</dd>
										</div>
										<div v-if="c.section" class="flex gap-1">
											<dt class="text-ink-gray-5">Section</dt>
											<dd>{{ c.section }}</dd>
										</div>
										<div v-if="c.faculty" class="flex gap-1">
											<dt class="text-ink-gray-5">Faculty</dt>
											<dd>{{ c.faculty }}</dd>
										</div>
									</dl>
								</li>
							</ul>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Badge, TabButtons } from "frappe-ui";
import { formatDate, formLink } from "../desk.js";
import { time12 } from "../format.js";

const props = defineProps({
	sessions: { type: Array, required: true },
	showClass: { type: Boolean, default: false },
	okLabel: { type: String, default: "To create" },
});

const STATUS = computed(() => ({
	ok: { label: props.okLabel, theme: "green" },
	warning: { label: "Warning", theme: "amber" },
	skipped: { label: "Skipped", theme: "gray" },
}));

const FILTERS = {
	all: () => true,
	create: (s) => s.status !== "skipped",
	warning: (s) => s.status === "warning",
	skipped: (s) => s.status === "skipped",
};
const count = (key) => props.sessions.filter(FILTERS[key]).length;

// Open on what needs a look: the skipped dates, else the warnings
const filter = ref(count("skipped") ? "skipped" : count("warning") ? "warning" : "create");
const tabs = computed(() => [
	{ value: "all", label: `All ${count("all")}` },
	{ value: "create", label: `${props.okLabel} ${count("create")}` },
	{ value: "warning", label: `Warnings ${count("warning")}` },
	{ value: "skipped", label: `Skipped ${count("skipped")}` },
]);
const rows = computed(() => props.sessions.filter(FILTERS[filter.value]));
</script>
