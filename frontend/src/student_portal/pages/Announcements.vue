<template>
	<div class="space-y-4">
		<PageHeader title="Announcements" description="Notices from the University for you.">
			<template v-if="counts.urgent" #actions>
				<StatusBadge status="Urgent" tone="danger" :label="`${counts.urgent} urgent`" />
			</template>
		</PageHeader>

		<LoadError v-if="res.error && !data" what="announcements" :error="res.error" :loading="res.loading" @retry="res.reload()" />
		<PageSkeleton v-else-if="!data" :blocks="['toolbar', 'list-5']" what="announcements" />

		<template v-else>
			<template v-if="active.length">
				<!-- Search + category -->
				<div class="sp-card flex flex-wrap items-center gap-2 p-3" role="search">
					<TextInput v-model="search" type="search" class="min-w-0 flex-[1_1_240px]" placeholder="Search announcements…" aria-label="Search announcements">
						<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
					</TextInput>
					<div v-if="categories.length > 1" class="sp-scroll-x flex max-w-full gap-1.5" role="group" aria-label="Filter by category">
						<Button
							v-for="c in ['', ...categories]"
							:key="c"
							size="sm"
							:variant="category === c ? 'solid' : 'subtle'"
							:class="category === c ? 'sp-btn-brand' : ''"
							:aria-pressed="category === c"
							:label="c || 'All'"
							@click="category = c"
						/>
					</div>
					<span class="ml-auto text-xs text-ink-gray-5" aria-live="polite"><strong class="text-ink-gray-8">{{ rows.length }}</strong> / {{ active.length }} shown</span>
				</div>

				<div v-if="rows.length" class="space-y-3">
					<AnnouncementCard v-for="a in rows" :key="a.name" :a="a" />
				</div>
				<div v-else class="sp-card">
					<EmptyState icon="lucide-filter-x" title="No announcements match" description="Try a different search term or category.">
						<template #action><Button icon-left="lucide-rotate-ccw" label="Reset filters" @click="reset" /></template>
					</EmptyState>
				</div>
			</template>
			<div v-else class="sp-card">
				<EmptyState
					icon="lucide-bell-off"
					ok
					title="You're all caught up"
					:description="`There are no active announcements right now. New notices from the University will appear here${past.length ? ', and recent ones are listed below' : ''}.`"
				/>
			</div>

			<PastAnnouncements v-if="past.length" :items="past" :page-size="data.past_page_size" :archive-days="data.archive_days" />
		</template>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, TextInput } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import LoadError from "../components/common/LoadError.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import EmptyState from "../components/common/EmptyState.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import AnnouncementCard from "../components/announcements/AnnouncementCard.vue";
import PastAnnouncements from "../components/announcements/PastAnnouncements.vue";
import { useAnnouncements } from "../composables/useHome";
import { useNotificationFeed } from "../../shared/notifications/feed";

const res = useAnnouncements();
const feed = useNotificationFeed("student");
// Seeing the list reads its announcements: the menu badge clears (and the bell's matching rows)
watch(
	() => !!res.data,
	(loaded) => loaded && feed.markAnnouncementsRead().catch(() => {}),
	{ immediate: true },
);
const data = computed(() => res.data);
const active = computed(() => data.value?.announcements || []);
const past = computed(() => data.value?.past_announcements || []);
const counts = computed(() => data.value?.counts || {});
const categories = computed(() => data.value?.categories || []);

const search = ref("");
const category = ref("");
function reset() {
	search.value = "";
	category.value = "";
}
const rows = computed(() => {
	const q = search.value.trim().toLowerCase();
	return active.value.filter((a) => (!category.value || a.announcement_type === category.value) && (!q || a.search_text.includes(q)));
});
</script>
