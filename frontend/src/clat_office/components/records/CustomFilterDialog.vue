<template>
	<!-- Custom filters: any field, an operator and a value (as Desk's Filter button). Apply keeps the
	     complete rows; the page sends them with the list's other filters. -->
	<Dialog v-model:open="open" title="Custom filters" size="2xl">
		<div>
			<p v-if="!rows.length" class="mb-3 text-p-sm text-ink-gray-5">No custom filters. Add one to filter on any field.</p>
			<div v-for="(r, i) in rows" :key="r.id" class="mb-2 grid grid-cols-1 items-end gap-2 sm:grid-cols-[1fr_10rem_1fr_auto]">
				<div>
					<span v-if="!i" class="clat-label mb-1.5 block">Field</span>
					<Combobox :model-value="r.fieldname || null" :options="fieldOptions" placeholder="Choose a field" :aria-label="`Filter ${i + 1} field`" @update:model-value="(v) => pickField(r, v)" />
				</div>
				<FormControl type="select" :label="i ? '' : 'Operator'" :options="ops(r)" :model-value="r.op" :disabled="!r.fieldname" @update:model-value="(v) => pickOp(r, v)" />
				<div>
					<span v-if="!i" class="clat-label mb-1.5 block">Value</span>
					<span v-if="!r.fieldname || ['is_set', 'not_set'].includes(r.op)" class="block h-7" />
					<FormControl v-else-if="field(r).fieldtype === 'Check'" type="select" :options="['Yes', 'No']" :model-value="r.value || 'Yes'" @update:model-value="(v) => (r.value = v)" />
					<MultiFilter
						v-else-if="isListRow(field(r), r.op)"
						:doctype="field(r).fieldtype === 'Link' ? field(r).options : ''"
						:options="field(r).fieldtype === 'Link' ? [] : selectOptions(field(r)).filter((o) => o.value !== NOT_SET)"
						:model-value="toList(r.value)"
						placeholder="Choose"
						:aria-label="`Filter ${i + 1} value`"
						@update:model-value="(v) => (r.value = v)"
					/>
					<FormControl v-else :type="inputType(field(r))" :model-value="r.value" placeholder="Value" @update:model-value="(v) => (r.value = v)" />
				</div>
				<Button variant="ghost" icon="lucide-trash-2" :aria-label="`Remove filter ${i + 1}`" @click="rows.splice(i, 1)" />
			</div>
			<Button icon-left="lucide-plus" label="Add a filter" @click="addRow" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button v-if="rows.length" variant="ghost" label="Remove all" @click="rows = []" />
				<Button variant="solid" label="Apply" @click="apply" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Combobox, Dialog, FormControl } from "frappe-ui";
import { computed, ref, watch } from "vue";
import MultiFilter from "../common/MultiFilter.vue";
import { customFilterTriple, isListRow, NOT_SET, operatorsFor, selectOptions, toList } from "../../utils/listFilters";

const props = defineProps({ fields: { type: Array, required: true } }); // customFilterFields(meta.fields)
const open = defineModel("open", { type: Boolean, default: false });
const applied = defineModel("rows", { type: Array, default: () => [] });

let nextId = 1;
const rows = ref([]);
watch(open, (o) => {
	if (o) rows.value = applied.value.map((r) => ({ ...r, id: nextId++ }));
	if (o && !rows.value.length) addRow();
});
const byName = computed(() => Object.fromEntries(props.fields.map((f) => [f.fieldname, f])));
const fieldOptions = computed(() => props.fields.map((f) => ({ label: f.label, value: f.fieldname })));
const field = (r) => byName.value[r.fieldname];
const ops = (r) => operatorsFor(field(r)).map(([value, label]) => ({ label, value }));
const inputType = (f) => (["Date", "Datetime"].includes(f.fieldtype) ? "date" : ["Int", "Float", "Currency", "Percent"].includes(f.fieldtype) ? "number" : "text");
function addRow() {
	rows.value.push({ id: nextId++, fieldname: "", op: "", value: "" });
}
function pickField(r, fieldname) {
	r.fieldname = fieldname || "";
	r.op = operatorsFor(field(r))[0]?.[0] || "";
	r.value = field(r)?.fieldtype === "Check" ? "Yes" : "";
}
function pickOp(r, op) {
	if (isListRow(field(r), op) !== isListRow(field(r), r.op)) r.value = ""; // ticked values and typed text do not mix
	r.op = op;
}
function apply() {
	// keep the complete rows only
	applied.value = rows.value.filter((r) => customFilterTriple(field(r), r)).map(({ fieldname, op, value }) => ({ fieldname, op, value }));
	open.value = false;
}
</script>
