<template>
	<!-- A record laid out like its desk form: tabs → sections → columns, fields by type -->
	<div class="space-y-4">
		<UnderlineTabs v-if="tabs.length > 1" v-model="tab" :options="tabs.map((t) => ({ label: t.label, value: t.key }))" variant="line" small />
		<template v-for="t in tabs" :key="t.key">
			<div v-show="t.key === current" class="space-y-4">
				<template v-for="s in t.sections" :key="s.key">
					<!-- A page can put its own block in front of a section: slot "section-<fieldname>" -->
					<slot v-if="$slots[`section-${s.key}`]" :name="`section-${s.key}`" :doc="doc" />
					<section
						v-if="sectionVisible(s)"
						class="rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm sm:p-5"
					>
						<h3 v-if="s.label" class="clat-heading mb-4 text-base font-bold text-clat-accent">{{ s.label }}</h3>
						<p v-if="s.field?.description" class="-mt-2 mb-4 text-p-sm text-ink-gray-5">{{ s.field.description }}</p>
						<!-- …or lay out the section's fields itself, in the same card: slot "section-body-<fieldname>"
						     (gets the section's shown fields by fieldname and whether each one can be edited) -->
						<slot
							v-if="$slots[`section-body-${s.key}`]"
							:name="`section-body-${s.key}`"
							:doc="doc"
							:fields="sectionFields(s)"
							:editable="(f) => !!f && !(isReadOnly(f, doc, null, readOnly) || lockedOnce(f))"
						/>
						<div v-else class="grid gap-x-6 gap-y-4" :class="gridClass(s)">
							<div v-for="(col, ci) in s.columns" :key="ci" class="min-w-0 space-y-4">
								<div v-for="f in col" v-show="shows(f)" :key="f.fieldname">
									<slot v-if="shows(f) && $slots[`field-${f.fieldname}`]" :name="`field-${f.fieldname}`" :doc="doc" :field="f" :editable="!(isReadOnly(f, doc, null, readOnly) || lockedOnce(f))" />
									<FieldInput
										v-else-if="shows(f)"
										v-model="doc[f.fieldname]"
										:field="f"
										:doc="doc"
										:child-fields="meta.children[f.options] || []"
										:read-only="isReadOnly(f, doc, null, readOnly) || lockedOnce(f)"
										:required="isRequired(f, doc)"
									/>
								</div>
							</div>
						</div>
					</section>
				</template>
			</div>
		</template>
	</div>
</template>

<script setup>
import UnderlineTabs from "../common/UnderlineTabs.vue";
import { computed, useSlots, watch } from "vue";
import { evalCondition, isReadOnly, isRequired, isVisible, layout } from "../../utils/fields";
import FieldInput from "./FieldInput.vue";
import { useFetchFrom } from "../../composables/useFetchFrom";

const props = defineProps({
	meta: { type: Object, required: true }, // office.get_record_meta
	readOnly: { type: Boolean, default: false },
	isNew: { type: Boolean, default: false },
});
const doc = defineModel({ type: Object, required: true });
// Link → fetch_from fields (e.g. a round's Programme Level from its CLAT Programme)
useFetchFrom(computed(() => props.meta), doc, computed(() => props.isNew));

const SKIP = new Set(["HTML", "Button", "Image", "Fold", "Heading"]);
// A page can replace any field (HTML ones included) with its own block: slot "field-<fieldname>"
const slots = useSlots();
const tabs = computed(() => layout(props.meta.fields.filter((f) => !SKIP.has(f.fieldtype) || slots[`field-${f.fieldname}`])));
// The open tab (a Tab Break fieldname); a page may bind it (v-model:tab), e.g. to keep it in the URL
const tab = defineModel("tab", { type: String, default: "" });
watch(tabs, (t) => { if (!tab.value && t.length) tab.value = t[0].key; }, { immediate: true });
const current = computed(() => (tabs.value.some((t) => t.key === tab.value) ? tab.value : tabs.value[0]?.key));

const shows = (f) => isVisible(f, doc.value);
const lockedOnce = (f) => !!f.set_only_once && !props.isNew && !!doc.value[f.fieldname];
const sectionVisible = (s) =>
	(!s.field || evalCondition(s.field.depends_on, doc.value)) && s.columns.some((c) => c.some(shows));
const sectionFields = (s) => Object.fromEntries(s.columns.flat().filter(shows).map((f) => [f.fieldname, f]));
const gridClass = (s) => {
	const n = s.columns.filter((c) => c.length).length;
	return n >= 3 ? "md:grid-cols-3" : n === 2 ? "md:grid-cols-2" : "";
};
</script>
