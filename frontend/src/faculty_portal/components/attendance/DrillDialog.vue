<template>
	<!-- The sessions behind a stat tile: search, sort, CSV export; a row opens the session. -->
	<Dialog :open="!!kind" size="5xl" :title="title" @update:open="(v) => !v && $emit('close')">
		<div class="-mt-1 flex flex-wrap items-center gap-2">
			<span class="text-sm text-ink-gray-6">{{ shown.length }} {{ shown.length === 1 ? "record" : "records" }}</span>
			<TextInput v-model="q" class="ml-auto w-full sm:w-56" size="sm" placeholder="Search…" aria-label="Search records">
				<template #prefix><span class="lucide-search size-3.5" aria-hidden="true" /></template>
			</TextInput>
			<Button size="sm" icon-left="lucide-download" label="Export CSV" :disabled="!shown.length" @click="exportCsv" />
		</div>
		<EmptyState v-if="!shown.length" compact icon="lucide-inbox" title="No records found." />
		<!-- Below 1024px: one card per session -->
		<ul v-else-if="phone" class="mt-3 max-h-[60vh] space-y-2 overflow-y-auto">
			<li v-for="r in shown" :key="r.name">
				<button type="button" class="w-full space-y-1.5 rounded-5 border border-fp-border p-3 text-left hover:bg-surface-gray-1" @click="$emit('open', r.row)">
					<div class="flex items-start justify-between gap-2">
						<span class="min-w-0 text-sm-semibold text-ink-gray-9">{{ r.course }}</span>
						<StatusBadge :status="r.status" :tone="SESSION_STATUS[r.status]?.tone || 'neutral'" :icon="false" />
					</div>
					<div class="flex flex-wrap gap-x-3 gap-y-1 text-xs text-ink-gray-6">
						<span class="inline-flex items-center gap-1"><span class="lucide-calendar size-3.5" aria-hidden="true" />{{ r.date }}</span>
						<span class="inline-flex items-center gap-1"><span class="lucide-clock size-3.5" aria-hidden="true" />{{ r.time }}</span>
						<span v-if="r.venue" class="inline-flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ r.venue }}</span>
					</div>
					<div class="flex flex-wrap gap-x-3 text-xs text-ink-gray-6">
						<span>{{ r.type }}</span>
						<span>{{ r.present }} / {{ r.students }} present</span>
						<span v-if="r.row.marked" class="font-semibold" :class="TONE_TEXT[attendanceBand(r.pct).tone]">{{ r.pct }}%</span>
					</div>
				</button>
			</li>
		</ul>
		<div v-else class="fp-scroll-x mt-3 max-h-[55vh] overflow-y-auto">
			<table class="w-full min-w-[820px] text-left text-sm">
				<thead class="sticky top-0 bg-surface-elevation-1">
					<tr class="border-b border-fp-border text-xs uppercase tracking-wide text-ink-gray-5">
						<th v-for="c in COLUMNS" :key="c.key" scope="col" class="px-2.5 py-2 font-semibold">
							<button type="button" class="inline-flex items-center gap-1 uppercase hover:text-ink-gray-8" @click="sortBy(c.key)">
								{{ c.label }}<span :class="[sortKey === c.key ? (dir > 0 ? 'lucide-arrow-up' : 'lucide-arrow-down') : 'lucide-chevrons-up-down opacity-40', 'size-3']" aria-hidden="true" />
							</button>
						</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="r in shown" :key="r.name" class="cursor-pointer border-b border-fp-border last:border-0 hover:bg-surface-gray-1" @click="$emit('open', r.row)">
						<td class="max-w-[260px] truncate px-2.5 py-2 font-medium text-ink-gray-9" :title="r.course">{{ r.course }}</td>
						<td class="whitespace-nowrap px-2.5 py-2">{{ r.date }}</td>
						<td class="whitespace-nowrap px-2.5 py-2">{{ r.time }}</td>
						<td class="px-2.5 py-2">{{ r.type }}</td>
						<td class="max-w-[140px] truncate px-2.5 py-2">{{ r.venue }}</td>
						<td class="px-2.5 py-2 tabular-nums">{{ r.students }}</td>
						<td class="px-2.5 py-2 tabular-nums">{{ r.present }}</td>
						<td class="px-2.5 py-2 font-semibold tabular-nums" :class="r.row.marked ? TONE_TEXT[attendanceBand(r.pct).tone] : 'text-ink-gray-4'" :title="r.row.marked ? attendanceBand(r.pct).label : ''">
							{{ r.row.marked ? `${r.pct}%` : "—" }}
						</td>
						<td class="px-2.5 py-2"><StatusBadge :status="r.status" :tone="SESSION_STATUS[r.status]?.tone || 'neutral'" :icon="false" /></td>
					</tr>
				</tbody>
			</table>
		</div>
	</Dialog>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Button, Dialog, TextInput } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import StatusBadge from "../common/StatusBadge.vue";
import { SESSION_STATUS, TONE_TEXT, attendanceBand, downloadCsv, toCsv } from "./helpers";

const props = defineProps({
	kind: { type: String, default: "" }, // completed | marked | pending | upcoming
	sessions: { type: Array, default: () => [] }, // sessions of the selected term
});
defineEmits(["close", "open"]);

const TITLES = { completed: "Completed Sessions", marked: "Marked Sessions", pending: "Pending Sessions", upcoming: "Upcoming Sessions" };
const COLUMNS = [
	{ key: "course", label: "Course" },
	{ key: "date", label: "Date" },
	{ key: "time", label: "Time" },
	{ key: "type", label: "Type" },
	{ key: "venue", label: "Venue" },
	{ key: "students", label: "Students" },
	{ key: "present", label: "Present" },
	{ key: "pct", label: "Att %" },
	{ key: "status", label: "Status" },
];
const title = computed(() => TITLES[props.kind] || "Sessions");

// Phones get cards instead of the nine-column table
const phoneQuery = window.matchMedia("(max-width: 1023px)");
const phone = ref(phoneQuery.matches);
const onPhone = (e) => (phone.value = e.matches);
phoneQuery.addEventListener("change", onPhone);
onBeforeUnmount(() => phoneQuery.removeEventListener("change", onPhone));
const q = ref("");
const sortKey = ref("");
const dir = ref(1);
watch(() => props.kind, () => ((q.value = ""), (sortKey.value = "")));

const rows = computed(() =>
	props.sessions
		.filter((s) => {
			if (s.not_held) return false;
			const st = s.computed_status;
			return props.kind === "marked" ? st === "Marked" : props.kind === "pending" ? st === "Pending" || st === "Active" : props.kind === "upcoming" ? st === "Upcoming" : st !== "Upcoming";
		})
		.map((s) => ({
			name: s.name, row: s, course: s.course_name, date: s.session_date_fmt, sortDate: s.session_date + s.from_time_sort,
			time: `${s.from_time} – ${s.to_time}`, type: s.session_type_label, venue: s.venue, students: s.total, present: s.present, pct: s.pct, status: s.computed_status,
		})),
);
const shown = computed(() => {
	const needle = q.value.trim().toLowerCase();
	let list = needle ? rows.value.filter((r) => COLUMNS.some((c) => String(r[c.key]).toLowerCase().includes(needle))) : rows.value;
	if (sortKey.value) {
		const k = sortKey.value === "date" ? "sortDate" : sortKey.value;
		list = [...list].sort((a, b) => (a[k] > b[k] ? 1 : a[k] < b[k] ? -1 : 0) * dir.value);
	}
	return list;
});
function sortBy(key) {
	if (sortKey.value === key) dir.value = -dir.value;
	else (sortKey.value = key), (dir.value = 1);
}
function exportCsv() {
	const stamp = new Date().toISOString().slice(0, 10).replace(/-/g, "");
	downloadCsv(`${title.value.replace(/\s+/g, "_")}_${stamp}.csv`, toCsv(COLUMNS, shown.value.map((r) => ({ ...r, pct: r.row.marked ? r.pct : "" }))));
}
</script>
