<template>
	<div>
		<PageHeader title="Settings" subtitle="University details, documents, reminder rules, payment and mail options for CLAT admissions" />
		<RecordEditor ref="editor" record-key="settings" name="CLAT Admission Settings" @saved="onSaved">
			<!-- Appearance tab: name, logo, colour and fonts of this app -->
			<template #field-appearance_editor="{ doc }">
				<AppearanceEditor :doc="doc" />
			</template>
			<!-- General tab: the wording printed on the fee documents, with candidate details and a preview -->
			<template #section-body-fee_wording_section="{ doc, fields, editable }">
				<DocumentWordingEditor :doc="doc" :fields="fields" :editable="editable" />
			</template>
			<!-- Fee Structure tab: fees, programme mails and links live on each CLAT Programme -->
			<template #field-programmes_help>
				<div class="space-y-3">
					<p class="text-p-sm text-ink-gray-6">
						Each programme has its own fee structure, Admission Form / Provisional Acceptance / University Fee mails and fee links.
						To admit to a new programme, add it under Programmes: no other change is needed.
					</p>
					<ul v-if="programmes.length" class="divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
						<li v-for="p in programmes" :key="p.name">
							<router-link :to="{ name: 'record', params: { recordKey: 'programmes', name: p.name } }" class="flex items-center justify-between gap-3 px-3 py-2.5 hover:bg-surface-gray-1">
								<span class="min-w-0">
									<span class="block truncate text-base text-ink-gray-9">{{ p.name }}</span>
									<span class="block truncate text-sm text-ink-gray-5">{{ p.programme_name }} · {{ p.programme_level }}{{ p.enabled ? "" : " · Disabled" }}</span>
								</span>
								<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
							</router-link>
						</li>
					</ul>
					<div class="flex flex-wrap gap-2">
						<Button icon-left="lucide-graduation-cap" label="Open Programmes" :route="{ name: 'records', params: { recordKey: 'programmes' } }" />
					</div>
				</div>
			</template>
		</RecordEditor>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed, ref } from "vue";
import PageHeader from "../components/layout/PageHeader.vue";
import RecordEditor from "../components/records/RecordEditor.vue";
import AppearanceEditor from "../components/settings/AppearanceEditor.vue";
import DocumentWordingEditor from "../components/settings/DocumentWordingEditor.vue";
import { session } from "../stores/session";
import { applyAppearance } from "../utils/theme";

const programmes = computed(() => session.boot?.programmes || []);
const editor = ref(null);

// the saved appearance applies at once (other users get it when they next open the app)
function onSaved() {
	const doc = editor.value?.state?.doc;
	if (doc) applyAppearance(doc);
}
</script>
