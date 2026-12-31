<template>
	<article class="sp-card sp-fade flex gap-3 p-4 sm:px-5" :class="BORDER[a.priority] || ''">
		<span class="flex size-10 shrink-0 items-center justify-center rounded-5" :class="TONE_BG[a.priority] || TONE_BG.Normal">
			<span :class="[TYPE_ICON[a.announcement_type] || 'lucide-megaphone', 'size-5']" aria-hidden="true" />
		</span>
		<div class="min-w-0 flex-1">
			<div class="flex flex-wrap items-center gap-1.5">
				<h2 class="mr-1 break-words text-base-semibold text-ink-gray-9">{{ a.title }}</h2>
				<StatusBadge v-if="a.is_new" status="New" tone="info" :icon="false" />
				<StatusBadge v-if="a.priority !== 'Normal'" :status="a.priority" :tone="a.priority === 'Urgent' ? 'danger' : 'warning'" />
				<StatusBadge :status="a.announcement_type" tone="neutral" :icon="false" />
			</div>
			<AnnouncementBody v-if="open" :id="`ann-${a.name}`" class="mt-2" :blocks="a.blocks" />
			<p v-else-if="a.preview" class="mt-1.5 break-words text-p-sm text-ink-gray-7">{{ a.preview }}</p>
			<div class="mt-2.5 flex flex-wrap items-center justify-between gap-2">
				<div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-gray-5">
					<span class="inline-flex items-center gap-1"><span class="lucide-calendar size-3.5" aria-hidden="true" />{{ a.publish_fmt }}<template v-if="ago"> · {{ ago }}</template></span>
					<span v-if="expiry" class="inline-flex items-center gap-1" :class="a.days_left <= 2 ? 'font-semibold text-sp-danger' : ''">
						<span class="lucide-calendar-x size-3.5" aria-hidden="true" />{{ expiry }}
					</span>
					<span v-if="a.audience" class="inline-flex items-center gap-1"><span class="lucide-users size-3.5" aria-hidden="true" />{{ a.audience }}</span>
				</div>
				<Button
					v-if="a.has_more"
					variant="ghost"
					size="sm"
					:icon-right="open ? 'lucide-chevron-up' : 'lucide-chevron-down'"
					:label="open ? 'Show less' : 'Read more'"
					:aria-expanded="open"
					:aria-controls="`ann-${a.name}`"
					@click="open = !open"
				/>
			</div>
		</div>
	</article>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import AnnouncementBody from "./AnnouncementBody.vue";
import { daysAgo, expiryLabel } from "../../utils/home";

const props = defineProps({
	// get_announcements row
	a: { type: Object, required: true },
});

// Short ones show in full; long ones open on "Read more"
const open = ref(!props.a.has_more);
const ago = computed(() => daysAgo(props.a.days_ago));
const expiry = computed(() => expiryLabel(props.a.days_left, props.a.expiry_fmt));

const TYPE_ICON = {
	Academic: "lucide-graduation-cap",
	Administrative: "lucide-landmark",
	Hostel: "lucide-bed-double",
	Placement: "lucide-briefcase",
	General: "lucide-megaphone",
};
const TONE_BG = {
	Urgent: "bg-sp-danger-soft text-sp-danger",
	Important: "bg-sp-warning-soft text-sp-warning",
	Normal: "bg-sp-accent-soft text-sp-accent",
};
const BORDER = { Urgent: "border-l-4 border-l-[var(--sp-danger)]", Important: "border-l-4 border-l-[var(--sp-warning)]" };
</script>
