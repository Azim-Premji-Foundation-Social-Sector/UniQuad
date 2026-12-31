<template>
	<!-- Sessions: a sortable table from 1024px (Type from 1280px), cards below; 10 per page. -->
	<div>
		<EmptyState v-if="!total" compact icon="lucide-calendar-off" title="No attendance sessions found" description="Attendance sessions will appear here once they are scheduled." />
		<EmptyState v-else-if="!rows.length" compact icon="lucide-search-x" title="No matching sessions" description="Try changing your filters.">
			<template #action><Button icon-left="lucide-rotate-ccw" label="Clear Filters" @click="$emit('clear')" /></template>
		</EmptyState>
		<template v-else>
			<div class="fp-scroll-x hidden lg:block">
				<table class="w-full min-w-[640px] text-left text-sm xl:min-w-[760px]">
					<thead>
						<tr class="border-b border-fp-border text-xs uppercase tracking-wide text-ink-gray-5">
							<th v-for="h in headers" :key="h.label" scope="col" class="px-3 py-2.5 font-semibold" :class="h.cls" :aria-sort="ariaSort(h)">
								<button v-if="h.sort" type="button" class="inline-flex items-center gap-1 uppercase hover:text-ink-gray-8" @click="$emit('sort', h.sort)">
									{{ h.label }}<span :class="[sortIcon(h), 'size-3.5']" aria-hidden="true" />
								</button>
								<span v-else>{{ h.label }}</span>
							</th>
						</tr>
					</thead>
					<tbody>
						<tr
							v-for="s in rows"
							:id="`session-${s.name}`"
							:key="s.name"
							class="cursor-pointer border-b border-fp-border last:border-0 hover:bg-surface-gray-1"
							:class="highlight === s.name ? 'bg-fp-accent-soft' : ''"
							@click="$emit('open', s)"
						>
							<td class="max-w-[220px] px-3 py-3 xl:max-w-[300px]">
								<div class="truncate font-semibold text-ink-gray-9" :title="`${s.course_name} (${s.class_name})`">{{ s.course_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ seqLabel(s) }}</div>
								<div v-if="s.programme_name" class="truncate text-xs text-ink-gray-5">{{ s.programme_name }}</div>
							</td>
							<td class="whitespace-nowrap px-3 py-3">
								<div class="font-medium text-ink-gray-8">{{ s.session_date_fmt }}</div>
								<div class="text-xs text-ink-gray-5">{{ s.from_time }} – {{ s.to_time }}</div>
							</td>
							<td class="hidden px-3 py-3 xl:table-cell"><span class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs-semibold text-ink-gray-7">{{ s.session_type_label }}</span></td>
							<td class="px-3 py-3 xl:whitespace-nowrap">
								<div class="text-ink-gray-8">{{ s.total }} students</div>
								<div class="text-xs text-ink-gray-5">Present: {{ s.present }} | Absent: {{ s.absent }}</div>
							</td>
							<td class="px-3 py-3"><SessionStatus :session="s" /></td>
							<td class="px-3 py-3 text-right">
								<Button size="sm" :variant="action(s).primary ? 'solid' : 'subtle'" :class="action(s).primary ? 'fp-btn-brand' : ''" :icon-left="action(s).icon" :label="action(s).label" @click.stop="$emit('open', s)" />
							</td>
						</tr>
					</tbody>
				</table>
			</div>
			<ul class="space-y-2.5 lg:hidden">
				<li v-for="s in rows" :key="s.name">
					<button type="button" class="fp-radius-sm w-full border border-fp-border p-3.5 text-left" :class="highlight === s.name ? 'bg-fp-accent-soft' : 'bg-fp-card'" @click="$emit('open', s)">
						<div class="flex items-start justify-between gap-2">
							<div class="min-w-0">
								<div class="text-sm-semibold text-ink-gray-9">{{ s.course_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ seqLabel(s) }} · {{ s.session_type_label }}</div>
							</div>
							<SessionStatus :session="s" />
						</div>
						<div class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-gray-6">
							<span class="flex items-center gap-1"><span class="lucide-calendar size-3.5" aria-hidden="true" />{{ s.session_date_fmt }}</span>
							<span class="flex items-center gap-1"><span class="lucide-clock size-3.5" aria-hidden="true" />{{ s.from_time }} – {{ s.to_time }}</span>
							<span class="flex items-center gap-1"><span class="lucide-users size-3.5" aria-hidden="true" />{{ s.present }}/{{ s.total }}</span>
						</div>
						<span class="mt-2.5 inline-flex items-center gap-1 text-sm-semibold text-fp-accent">
							<span :class="[action(s).icon, 'size-4']" aria-hidden="true" />{{ action(s).label }}
						</span>
					</button>
				</li>
			</ul>
			<div class="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm text-ink-gray-6">
				<span>Showing {{ rows.length }} of {{ count }} sessions</span>
				<div v-if="pages > 1" class="flex items-center gap-1">
					<Button size="sm" icon="lucide-chevron-left" aria-label="Previous page" :disabled="page <= 1" @click="$emit('page', page - 1)" />
					<Button v-for="p in pageList" :key="p.key" size="sm" :variant="p.n === page ? 'solid' : 'ghost'" :class="p.n === page ? 'fp-btn-brand' : ''" :label="p.label" :disabled="!p.n" @click="p.n && $emit('page', p.n)" />
					<Button size="sm" icon="lucide-chevron-right" aria-label="Next page" :disabled="page >= pages" @click="$emit('page', page + 1)" />
				</div>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import SessionStatus from "./SessionStatus.vue";

const props = defineProps({
	rows: { type: Array, default: () => [] }, // the page's sessions
	count: { type: Number, default: 0 }, // after filters
	total: { type: Number, default: 0 }, // before filters
	page: { type: Number, default: 1 },
	pages: { type: Number, default: 1 },
	tab: { type: String, default: "att" },
	sort: { type: Object, default: () => ({ key: "", dir: 1 }) },
	highlight: { type: String, default: "" },
});
defineEmits(["open", "sort", "page", "clear"]);

const headers = [
	{ label: "Course", sort: "course" },
	{ label: "Date & Time", sort: "date" },
	{ label: "Type", cls: "hidden xl:table-cell" },
	{ label: "Students", sort: "students" },
	{ label: "Status" },
	{ label: "Action" },
];
const sortIcon = (h) => (props.sort.key !== h.sort ? "lucide-chevrons-up-down opacity-50" : props.sort.dir > 0 ? "lucide-arrow-up" : "lucide-arrow-down");
const ariaSort = (h) => (h.sort && props.sort.key === h.sort ? (props.sort.dir > 0 ? "ascending" : "descending") : undefined);
const seqLabel = (s) => (s.seq ? `${s.category === "oh" ? "Office Hours" : "Session"} ${s.seq} of ${s.seq_total}` : s.status);

function action(s) {
	if (s.locked) return { label: "View", icon: "lucide-eye" };
	if (props.tab !== "att" && s.computed_status !== "Upcoming" && !s.not_held) return { label: "Grade", icon: "lucide-star", primary: true };
	if (s.computed_status === "Pending" || (s.computed_status === "Active" && !s.marked)) return { label: "Mark", icon: "lucide-user-check", primary: true };
	return { label: "View", icon: "lucide-eye" };
}

const pageList = computed(() => {
	const n = props.pages;
	const cur = props.page;
	const want = new Set([1, n, cur - 1, cur, cur + 1].filter((p) => p >= 1 && p <= n));
	const out = [];
	let prev = 0;
	for (const p of [...want].sort((a, b) => a - b)) {
		if (p - prev > 1) out.push({ key: `gap${p}`, label: "…", n: 0 });
		out.push({ key: p, label: String(p), n: p });
		prev = p;
	}
	return out;
});
</script>
