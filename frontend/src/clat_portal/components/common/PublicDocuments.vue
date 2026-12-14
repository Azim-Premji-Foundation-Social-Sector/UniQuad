<template>
	<!-- FAQs, Admission Notification, brochure … (CLAT Admission Settings → Portal documents and
	     each Active round's notification). Hidden while there is nothing to show. -->
	<component :is="card ? SectionCard : 'div'" v-if="hasContent" v-bind="card ? { title: 'Documents & notices', description: 'Read these before you log in.' } : {}">
		<h3 v-if="!card" class="mb-2 text-base-semibold text-ink-gray-8">Documents &amp; notices</h3>
		<div v-if="filters.length" class="mb-3 flex flex-wrap gap-1.5" role="group" aria-label="Show documents for">
			<Button
				v-for="f in filters"
				:key="f.value"
				size="sm"
				:variant="shown === f.value ? 'solid' : 'subtle'"
				:label="f.label"
				:aria-pressed="shown === f.value"
				@click="shown = f.value"
			/>
		</div>
		<Alert
			v-if="docs.error"
			theme="red"
			title="The documents could not be loaded"
			:description="docs.error"
			:primary-action="{ label: 'Try again', loading: docs.loading, onClick: () => docs.reload() }"
		/>
		<ul v-else class="divide-y divide-outline-gray-1">
			<li v-for="d in rows" :key="d.id" class="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
				<span class="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-full bg-clat-accent-soft text-clat-accent">
					<span :class="d.id.startsWith('round:') ? 'lucide-megaphone' : 'lucide-file-text'" class="size-4" aria-hidden="true" />
				</span>
				<div class="min-w-0 flex-1">
					<p class="break-words text-base-medium text-ink-gray-9">{{ d.title }}</p>
					<p class="text-p-sm text-ink-gray-5">
						{{ [d.level !== "All" ? d.level_label || d.level : "", d.date ? fmtDate(d.date) : "", d.file_type ? d.file_type.toUpperCase() : ""].filter(Boolean).join(" · ") }}
					</p>
					<p v-if="d.description" class="mt-0.5 break-words text-p-sm text-ink-gray-7">{{ d.description }}</p>
				</div>
				<!-- a plain link: frappe-ui's Button drops aria-label, and each row needs its own name -->
				<a
					:href="fileLinks.publicDocument(d.id)"
					:aria-label="`Download ${d.title}`"
					class="inline-flex h-7 shrink-0 items-center gap-1.5 rounded-4 bg-surface-gray-2 px-2 text-base text-ink-gray-8 hover:bg-surface-gray-3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-outline-gray-3"
				>
					<span class="lucide-download size-4" aria-hidden="true" />
					<span class="hidden sm:inline">Download</span>
				</a>
			</li>
		</ul>
	</component>
</template>

<script setup>
import { Alert, Button } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { usePublicDocuments } from "../../composables/usePublicDocuments";
import { fileLinks } from "../../services/clat";
import { fmtDate } from "../../../shared/clat/format";
import SectionCard from "./SectionCard.vue";

const props = defineProps({
	level: { type: String, default: "" }, // "UG" / "PG": a logged-in candidate's; "" on the login page
	card: { type: Boolean, default: false }, // its own card (login page) or a block in another card
	visible: { type: Boolean, default: false }, // v-model:visible, written by this component only
});

const docs = usePublicDocuments(() => props.level);
// UG / PG as candidates know them: the server names the programmes of each level (level_label)
const levelLabel = (l) => (docs.data || []).find((d) => d.level === l && d.level_label)?.level_label || l;

// UG / PG buttons only when both levels have documents (login page only)
const shown = ref("All");
const filters = computed(() => {
	const levels = new Set((docs.data || []).map((d) => d.level));
	if (props.level || !levels.has("UG") || !levels.has("PG")) return [];
	return [
		{ value: "All", label: "All" },
		{ value: "UG", label: levelLabel("UG") },
		{ value: "PG", label: levelLabel("PG") },
	];
});
const rows = computed(() => (docs.data || []).filter((d) => shown.value === "All" || d.level === "All" || d.level === shown.value));
// shown once there is something to show (no flash while loading, nothing when the list is empty);
// an error still shows, it is never hidden silently
const hasContent = computed(() => !!docs.error || (docs.data?.length || 0) > 0);
// v-model:visible: the login page lays out the login card alone while there is nothing to show
const emit = defineEmits(["update:visible"]);
watch(hasContent, (v) => emit("update:visible", v), { immediate: true });
</script>
