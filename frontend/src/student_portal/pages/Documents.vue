<template>
	<div class="space-y-4">
		<PageHeader title="Document Downloads" description="ID card, transcripts, and uploaded documents" />

		<LoadError v-if="res.error && !data" what="your documents" :error="res.error" :loading="res.loading" @retry="res.reload()" />
		<PageSkeleton v-else-if="!data" :blocks="['kpi-3', 'list-4', 'list-3']" what="your documents" />

		<template v-else>
			<div class="grid grid-cols-1 gap-3 min-[420px]:grid-cols-3">
				<KpiTile label="Documents Ready" icon="lucide-folder-check" :value="String(data.counts.total)" />
				<KpiTile label="Transcripts" icon="lucide-scroll-text" :value="String(data.counts.transcripts)" />
				<KpiTile label="ID Cards" icon="lucide-id-card" :value="String(data.counts.id_cards)" />
			</div>

			<IdCardPanel
				:card="data.id_card"
				:photo="data.photo"
				:student-name="session.student?.full_name || ''"
				:student-id="session.student?.student_id || ''"
				:pdf-url="data.id_card ? homeFiles.recordPdf('ID Card Generation', data.id_card.name) : ''"
				:support-on="!!session.menu.support"
			/>

			<SectionCard title="Transcripts" icon="lucide-scroll-text" flush>
				<ul v-if="data.transcripts.length" class="divide-y divide-[var(--sp-border)]">
					<li v-for="t in data.transcripts" :key="t.name" class="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
						<div class="min-w-0">
							<p class="text-sm-semibold text-ink-gray-9">{{ t.title }}</p>
							<p class="text-xs text-ink-gray-5">{{ t.name }}<template v-if="t.generated_on"> · Generated {{ t.generated_on }}</template></p>
						</div>
						<div class="flex items-center gap-2">
							<StatusBadge :status="t.status" :tone="t.status === 'Generated' ? 'success' : 'danger'" :icon="false" />
							<Button icon-left="lucide-download" label="Download" :href="homeFiles.recordPdf('Student Transcript', t.name)" />
						</div>
					</li>
				</ul>
				<EmptyState v-else compact icon="lucide-scroll-text" title="Generated transcripts will appear here." />
			</SectionCard>

			<SectionCard v-if="data.show_uploaded && data.uploaded.length" title="My Uploaded Documents" icon="lucide-file-up" flush>
				<ul class="divide-y divide-[var(--sp-border)]">
					<li v-for="d in data.uploaded" :key="d.fieldname" class="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
						<div class="min-w-0">
							<p class="text-sm-semibold text-ink-gray-9">{{ d.label }}</p>
							<p class="text-xs text-ink-gray-5">Uploaded to your student record</p>
						</div>
						<Button icon-left="lucide-download" label="Download" :href="homeFiles.studentMasterDocument(d.fieldname)" />
					</li>
				</ul>
			</SectionCard>
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import { session } from "../stores/session";
import { useDocuments } from "../composables/useHome";
import { homeFiles } from "../services/home";
import PageHeader from "../components/common/PageHeader.vue";
import LoadError from "../components/common/LoadError.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import SectionCard from "../components/common/SectionCard.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import EmptyState from "../components/common/EmptyState.vue";
import KpiTile from "../components/common/KpiTile.vue";
import IdCardPanel from "../components/documents/IdCardPanel.vue";

const res = useDocuments();
const data = computed(() => res.data);
</script>
