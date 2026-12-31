<template>
	<!-- Expired in the last `archiveDays` days, grouped by expiry month, shown `pageSize` at a time -->
	<SectionCard title="Past Announcements" icon="lucide-history" :description="`${items.length} expired in the last ${archiveDays} days`" flush>
		<div v-if="paged" class="flex flex-wrap items-center gap-2 border-b border-sp-border px-4 py-3 sm:px-5">
			<TextInput v-model="query" type="search" class="min-w-0 flex-[1_1_220px]" placeholder="Search past announcements…" aria-label="Search past announcements" @update:model-value="limit = pageSize">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</TextInput>
			<span class="text-xs text-ink-gray-5" aria-live="polite">Showing {{ shown.length }} of {{ matches.length }}</span>
		</div>
		<div v-if="shown.length" class="divide-y divide-[var(--sp-border)]">
			<template v-for="g in groups" :key="g.month">
				<h3 class="bg-surface-gray-1 px-4 py-1.5 text-xs font-bold uppercase tracking-wide text-ink-gray-5 sm:px-5">{{ g.month }}</h3>
				<details v-for="a in g.items" :key="a.name" class="group">
					<summary class="flex min-h-11 cursor-pointer list-none items-center gap-2.5 px-4 py-2.5 sm:px-5 [&::-webkit-details-marker]:hidden">
						<span :class="[TYPE_ICON[a.announcement_type] || 'lucide-megaphone', 'size-4 shrink-0 text-ink-gray-5']" aria-hidden="true" />
						<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-8">{{ a.title }}</span>
						<StatusBadge v-if="a.priority !== 'Normal'" :status="a.priority" :tone="a.priority === 'Urgent' ? 'danger' : 'warning'" :icon="false" class="max-sm:hidden" />
						<span class="shrink-0 text-xs text-ink-gray-5 max-sm:hidden">{{ a.publish_fmt }} – {{ a.expiry_fmt }}</span>
						<span class="lucide-chevron-down size-4 shrink-0 text-ink-gray-5 transition-transform group-open:rotate-180" aria-hidden="true" />
					</summary>
					<div class="px-4 pb-4 sm:px-5">
						<p class="mb-2 text-xs text-ink-gray-5 sm:hidden">{{ a.publish_fmt }} – {{ a.expiry_fmt }}</p>
						<AnnouncementBody v-if="a.blocks.length" :blocks="a.blocks" />
						<p v-else class="text-p-sm text-ink-gray-5">—</p>
					</div>
				</details>
			</template>
		</div>
		<EmptyState v-else compact icon="lucide-search-x" title="No past announcements match your search." />
		<div v-if="paged && (left > 0 || limit > pageSize)" class="flex flex-wrap justify-center gap-2 border-t border-sp-border p-3">
			<Button v-if="left > 0" icon-left="lucide-chevron-down" :label="`Show ${Math.min(pageSize * 2, left)} more`" @click="limit += pageSize * 2" />
			<Button v-if="limit > pageSize && matches.length > pageSize" variant="ghost" icon-left="lucide-chevron-up" label="Show less" @click="limit = pageSize" />
		</div>
	</SectionCard>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, TextInput } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import AnnouncementBody from "./AnnouncementBody.vue";

const props = defineProps({
	// get_announcements past_announcements rows (with month_label)
	items: { type: Array, default: () => [] },
	pageSize: { type: Number, default: 5 },
	archiveDays: { type: Number, default: 180 },
});

const TYPE_ICON = { Academic: "lucide-graduation-cap", Administrative: "lucide-landmark", Hostel: "lucide-bed-double", Placement: "lucide-briefcase" };

const query = ref("");
const limit = ref(props.pageSize);
const paged = computed(() => props.items.length > props.pageSize);
const matches = computed(() => {
	const q = query.value.trim().toLowerCase();
	return q ? props.items.filter((a) => a.search_text.includes(q)) : props.items;
});
const shown = computed(() => (paged.value ? matches.value.slice(0, limit.value) : matches.value));
const left = computed(() => matches.value.length - shown.value.length);
const groups = computed(() => {
	const out = [];
	for (const a of shown.value) {
		if (!out.length || out[out.length - 1].month !== a.month_label) out.push({ month: a.month_label, items: [] });
		out[out.length - 1].items.push(a);
	}
	return out;
});
</script>
