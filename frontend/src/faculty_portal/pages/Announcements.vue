<template>
	<div class="fp-stack">
		<PageHeader title="Announcements" description="Notices from the administration for faculty.">
			<template v-if="res.data?.counts?.urgent" #actions>
				<StatusBadge status="Urgent" tone="danger" :label="`${res.data.counts.urgent} urgent`" />
			</template>
		</PageHeader>

		<LoadError v-if="res.error" what="announcements" :error="res.error" :loading="res.loading" @retry="res.reload()" />

		<template v-else>
			<!-- Filters -->
			<div class="fp-card flex flex-wrap items-center gap-2 p-3">
				<TextInput v-model="search" class="min-w-0 flex-[1_1_240px]" placeholder="Search announcements…" aria-label="Search announcements">
					<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
				</TextInput>
				<FormControl v-model="type" type="select" class="w-full sm:w-44" :options="typeOptions" aria-label="Type" />
				<FormControl v-model="priority" type="select" class="w-full sm:w-44" :options="priorityOptions" aria-label="Priority" />
				<Button v-if="filtered" variant="ghost" icon-left="lucide-rotate-ccw" label="Reset" @click="reset" />
			</div>

			<div v-if="res.loading && !res.data" class="space-y-3">
				<Skeleton v-for="i in 4" :key="i" class="h-20 w-full rounded-6" />
			</div>
			<div v-else-if="!rows.length" class="fp-card">
				<EmptyState
					v-if="!all.length"
					icon="lucide-megaphone"
					title="No announcements yet"
					description="Faculty announcements will appear here when the administration publishes them."
				/>
				<EmptyState v-else icon="lucide-search-x" title="No matching announcements" description="Try changing your search or filters.">
					<template #action><Button label="Clear filters" @click="reset" /></template>
				</EmptyState>
			</div>
			<ul v-else class="space-y-3">
				<li v-for="a in rows" :key="a.name" class="fp-card fp-fade overflow-hidden">
					<button
						type="button"
						class="flex w-full items-start gap-3 p-4 text-left hover:bg-surface-gray-1 sm:px-5"
						:aria-expanded="isOpen(a)"
						:aria-controls="`ann-${a.name}`"
						@click="toggle(a)"
					>
						<span class="flex size-10 shrink-0 items-center justify-center rounded-5" :class="TONE_BG[a.priority] || TONE_BG.Normal">
							<span :class="[TYPE_ICON[a.announcement_type] || 'lucide-megaphone', 'size-5']" aria-hidden="true" />
						</span>
						<span class="min-w-0 flex-1">
							<span class="block text-base-semibold text-ink-gray-9">{{ a.title }}</span>
							<span class="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-ink-gray-6">
								<StatusBadge :status="a.announcement_type" tone="neutral" :icon="false" />
								<StatusBadge :status="a.priority" :tone="PRIORITY_TONE[a.priority]" :icon="false" />
								<StatusBadge v-if="a.target_audience !== 'All Faculty'" :status="a.target_audience" tone="info" :icon="false" />
								<span class="inline-flex items-center gap-1"><span class="lucide-calendar size-3.5" aria-hidden="true" />{{ a.publish_fmt }}</span>
								<span v-if="a.expiry_fmt" class="inline-flex items-center gap-1"><span class="lucide-calendar-x size-3.5" aria-hidden="true" />Expires {{ a.expiry_fmt }}</span>
							</span>
						</span>
						<span class="lucide-chevron-down mt-2 size-4 shrink-0 text-ink-gray-5 transition-transform" :class="isOpen(a) ? 'rotate-180' : ''" aria-hidden="true" />
					</button>
					<div v-show="isOpen(a)" :id="`ann-${a.name}`" class="border-t border-fp-border px-4 py-4 sm:px-5">
						<!-- Text Editor HTML, sanitised on the server (slcm.faculty_portal.announcements) -->
						<div v-if="a.content" class="fp-prose text-p-base text-ink-gray-8" v-html="a.content" />
						<p v-else class="text-p-sm italic text-ink-gray-5">No content provided.</p>
					</div>
				</li>
			</ul>
		</template>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, FormControl, Skeleton, TextInput } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import { useAnnouncements } from "../composables/usePortalData";
import { useNotificationFeed } from "../../shared/notifications/feed";

const res = useAnnouncements();
const feed = useNotificationFeed("faculty");
// Seeing the list reads its announcements: the menu badge clears (and the bell's matching rows)
watch(
	() => !!res.data,
	(loaded) => loaded && feed.markAnnouncementsRead().catch(() => {}),
	{ immediate: true },
);
const all = computed(() => res.data?.announcements || []);

const search = ref("");
const type = ref("");
const priority = ref("");
const typeOptions = computed(() => [{ label: "All types", value: "" }, ...(res.data?.types || []).map((t) => ({ label: t, value: t }))]);
const priorityOptions = [
	{ label: "All priorities", value: "" },
	{ label: "Urgent", value: "Urgent" },
	{ label: "Important", value: "Important" },
	{ label: "Normal", value: "Normal" },
];
const filtered = computed(() => !!(search.value || type.value || priority.value));
function reset() {
	search.value = type.value = priority.value = "";
}

const rows = computed(() => {
	const q = search.value.trim().toLowerCase();
	return all.value.filter(
		(a) =>
			(!q || a.title.toLowerCase().includes(q) || a.announcement_type.toLowerCase().includes(q)) &&
			(!type.value || a.announcement_type === type.value) &&
			(!priority.value || a.priority === priority.value),
	);
});

// Urgent announcements open on arrival (as before); the rest on click
const open = ref(new Set());
watch(all, (list) => (open.value = new Set(list.filter((a) => a.priority === "Urgent").map((a) => a.name))), { immediate: true });
const isOpen = (a) => open.value.has(a.name);
function toggle(a) {
	const next = new Set(open.value);
	next.has(a.name) ? next.delete(a.name) : next.add(a.name);
	open.value = next;
}

const TYPE_ICON = {
	Academic: "lucide-graduation-cap",
	Administrative: "lucide-landmark",
	Examination: "lucide-clipboard-list",
	Research: "lucide-flask-conical",
	General: "lucide-megaphone",
};
const PRIORITY_TONE = { Urgent: "danger", Important: "warning", Normal: "info" };
const TONE_BG = {
	Urgent: "bg-fp-danger-soft text-fp-danger",
	Important: "bg-fp-warning-soft text-fp-warning",
	Normal: "bg-fp-accent-soft text-fp-accent",
};
</script>
