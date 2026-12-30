<template>
	<!-- Settings → Wording on fee documents: one card per text, details to insert, and how it prints for a
	     candidate. Edits the settings record (`doc`); the page's Save stores it. An empty box prints the
	     standard wording (slcm/admission/clat/receipt.py REMARKS). -->
	<div class="space-y-4">
		<div v-if="canEdit" class="rounded-lg bg-surface-gray-1 p-3">
			<div class="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
				<p class="text-sm font-medium text-ink-gray-8">Insert a candidate detail</p>
				<p class="text-xs text-ink-gray-5">Adds it to {{ labelOf(target) }} where the cursor is</p>
			</div>
			<div class="mt-2 flex flex-wrap gap-1.5">
				<button
					v-for="c in chips"
					:key="c.code"
					type="button"
					class="rounded-full border border-outline-gray-2 bg-surface-base px-2.5 py-1 text-xs text-ink-gray-7 transition hover:border-outline-gray-4 hover:text-ink-gray-9 disabled:cursor-not-allowed disabled:opacity-40"
					:disabled="c.only && !c.only.includes(target)"
					:title="c.code"
					@click="insert(c.code)"
				>
					{{ c.label }}
				</button>
			</div>
		</div>

		<div v-for="w in items" :key="w.field" class="rounded-lg border border-outline-gray-2 p-4">
			<div class="flex flex-wrap items-start justify-between gap-2">
				<div class="min-w-0">
					<h4 class="text-base font-semibold text-ink-gray-9">{{ w.label }}</h4>
					<p class="mt-0.5 text-sm text-ink-gray-5">{{ w.where }}</p>
				</div>
				<div class="flex items-center gap-2">
					<Badge :theme="custom(w.field) ? 'blue' : 'gray'" :label="custom(w.field) ? 'Custom' : 'Standard wording'" />
					<template v-if="canEdit">
						<Button
							v-if="!custom(w.field) && !doc[w.field]"
							size="sm"
							icon-left="lucide-pencil"
							label="Edit"
							:disabled="!defaults[w.field]"
							@click="startFromStandard(w.field)"
						/>
						<Button v-else-if="custom(w.field)" size="sm" variant="ghost" icon-left="lucide-rotate-ccw" label="Use standard" @click="useStandard(w.field)" />
					</template>
				</div>
			</div>

			<CodeArea
				v-if="doc[w.field] || target === w.field && editing"
				:ref="(c) => (areas[w.field] = c)"
				v-model="doc[w.field]"
				class="mt-3"
				height="124px"
				:readonly="!canEdit"
				:aria-label="w.label"
				@focus="target = w.field"
			/>

			<div class="mt-3 rounded-md border border-dashed border-outline-gray-2 px-3 py-2">
				<p class="text-xs text-ink-gray-5">
					Preview<span v-if="previews[w.field]?.candidate_name"> · {{ previews[w.field].candidate_name }}</span>
				</p>
				<p v-if="previews[w.field]?.error" class="mt-1 text-sm text-ink-red-4">{{ previews[w.field].error }}</p>
				<p v-else-if="previews[w.field]" class="mt-1 text-p-sm text-ink-gray-8">{{ previews[w.field].text || "(nothing: the line is left out)" }}</p>
				<p v-else class="mt-1 text-sm text-ink-gray-4">Loading…</p>
			</div>
		</div>
	</div>
</template>

<script setup>
import { Badge, Button } from "frappe-ui";
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { officeApi } from "../../services/office";
import { errorMessage } from "../../../shared/clat/notify";
import CodeArea from "../mail/CodeArea.vue";

const props = defineProps({
	doc: { type: Object, required: true },
	fields: { type: Object, default: () => ({}) }, // the section's shown fields by fieldname
	editable: { type: Function, default: () => false },
});

const STRUCTURE = ["fee_structure_intro", "fee_structure_note", "fee_structure_bank_note"];
const WORDING = [
	{ field: "e_receipt_remarks", label: "Electronic Fee Receipt: Remarks", where: "The Remarks line under the amount in words." },
	{ field: "fee_receipt_remarks", label: "Fee Receipt: note", where: "The note under the fee table." },
	{ field: "fee_structure_intro", label: "Fee Structure: opening paragraph", where: "The paragraph under the heading (fee certificate for education loans)." },
	{ field: "fee_structure_bank_note", label: "Fee Structure: bank transfer line", where: "The sentence above the University's bank account." },
	{ field: "fee_structure_note", label: "Fee Structure: note", where: "The note above the University's bank account." },
];
// what the remarks templates can use (receipt.py remarks_context)
const chips = [
	{ label: "Candidate name", code: "{{ candidate_name }}" },
	{ label: "Admit card no.", code: "{{ doc.admit_card_number }}" },
	{ label: "CLAT year", code: "{{ clat_year }}" },
	{ label: "Academic year", code: "{{ academic_year }}" },
	{ label: "Allotment list", code: "{{ allotment_list }}" },
	{ label: "Programme", code: "{{ programme }}", only: STRUCTURE },
	{ label: "Payment mode", code: "{{ payment_mode }}" },
	{ label: "Amount paid", code: "{{ amt(amount_paid) }}" },
	{ label: "CLAT fees paid", code: "{{ amt(clat_fees) }}" },
	{ label: "Financial aid", code: "{{ amt(financial_aid) }}" },
	{ label: "Aid on tuition", code: "{{ amt(aid_tuition) }}" },
	{ label: "Aid on housing", code: "{{ amt(aid_housing) }}" },
	{ label: "Only if CLAT fees were paid…", code: "{% if clat_fees %} {% endif %}" },
];

const items = computed(() => WORDING.filter((w) => props.fields[w.field]));
const canEdit = computed(() => items.value.some((w) => props.editable(props.fields[w.field])));
const defaults = ref({});
const previews = reactive({});
const areas = reactive({});
const target = ref(WORDING[0].field);
const editing = ref(false);

const labelOf = (f) => WORDING.find((w) => w.field === f)?.label || "";
const norm = (t) => (t || "").trim().replace(/\s+/g, " ");
const custom = (f) => !!norm(props.doc[f]) && norm(props.doc[f]) !== norm(defaults.value[f]);

async function startFromStandard(f) {
	props.doc[f] = defaults.value[f] || "";
	target.value = f;
	editing.value = true;
	await nextTick();
	areas[f]?.el?.focus();
}
function useStandard(f) {
	props.doc[f] = defaults.value[f] || "";
}

async function insert(code) {
	const f = target.value;
	if (!props.doc[f]) {
		await startFromStandard(f);
	}
	const el = areas[f]?.el;
	const text = props.doc[f] || "";
	const at = el && el.selectionStart != null ? el.selectionStart : text.length;
	const end = el && el.selectionEnd != null ? el.selectionEnd : at;
	props.doc[f] = text.slice(0, at) + code + text.slice(end);
	await nextTick();
	if (el) {
		el.focus();
		el.selectionStart = el.selectionEnd = at + code.length;
	}
}

// how each text prints for a recent candidate, again shortly after a change
const timers = {};
async function preview(f) {
	try {
		previews[f] = await officeApi.previewDocumentWording(f, props.doc[f]);
	} catch (e) {
		previews[f] = { error: errorMessage(e) };
	}
}
for (const w of WORDING) {
	watch(
		() => props.doc[w.field],
		() => {
			clearTimeout(timers[w.field]);
			timers[w.field] = setTimeout(() => preview(w.field), 500);
		},
	);
}
onMounted(async () => {
	try {
		defaults.value = await officeApi.documentWordingDefaults();
	} catch {
		defaults.value = {};
	}
	items.value.forEach((w) => preview(w.field));
});
</script>
