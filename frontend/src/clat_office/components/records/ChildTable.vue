<template>
	<!-- A child table: rows listed with their main columns; a row opens in a dialog to edit -->
	<div class="min-w-0">
		<div class="mb-1.5 flex items-center justify-between gap-2">
			<div class="text-xs text-ink-gray-5">{{ field.label }} <span class="tabular-nums">({{ rows.length }})</span></div>
			<Button v-if="!readOnly" size="sm" icon-left="lucide-plus" label="Add row" @click="add" />
		</div>
		<div class="relative overflow-x-auto rounded-4 border border-outline-gray-2">
			<table class="w-full min-w-[480px] text-sm">
				<thead class="bg-surface-gray-1 text-left text-xs text-ink-gray-5">
					<tr>
						<th class="w-10 px-3 py-2">#</th>
						<th v-for="c in columns" :key="c.fieldname" class="px-3 py-2 font-normal" :class="numeric(c) && 'text-right'">{{ c.label }}</th>
						<!-- pinned right: a wide table (scrolling sideways) keeps its row actions in view -->
						<th class="sticky right-0 w-20 bg-surface-gray-1 px-3 py-2"><span class="sr-only">Actions</span></th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="(row, i) in rows" :key="row.name || `new-${i}`" class="group border-t border-outline-gray-1 hover:bg-surface-gray-1">
						<td class="px-3 py-2 tabular-nums text-ink-gray-5">{{ i + 1 }}</td>
						<td v-for="c in columns" :key="c.fieldname" class="px-3 py-2 text-ink-gray-8" :class="numeric(c) ? ['text-right tabular-nums', wide ? 'whitespace-nowrap' : 'max-w-[240px] truncate'] : wide ? 'min-w-[110px] max-w-[160px] break-words' : 'max-w-[240px] truncate'" :title="display(c, row[c.fieldname])">{{ display(c, row[c.fieldname]) }}</td>
						<td class="sticky right-0 bg-surface-base px-2 py-1 text-right whitespace-nowrap group-hover:bg-surface-gray-1">
							<Button size="sm" variant="ghost" :icon="readOnly ? 'lucide-eye' : 'lucide-pencil'" :aria-label="`Open row ${i + 1}`" @click="open(i)" />
							<Button v-if="!readOnly" size="sm" variant="ghost" icon="lucide-trash-2" :aria-label="`Remove row ${i + 1}`" @click="remove(i)" />
						</td>
					</tr>
					<tr v-if="!rows.length">
						<td :colspan="columns.length + 2" class="px-3 py-4 text-center text-p-sm text-ink-gray-4">No rows</td>
					</tr>
				</tbody>
			</table>
		</div>
		<ChildRowDialog
			v-if="editing"
			v-model:open="dialogOpen"
			:title="`${field.label} · row ${editingIndex + 1}`"
			:fields="fields"
			:row="editing"
			:parent="parent"
			:read-only="readOnly"
			@save="saveRow"
		/>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed, ref } from "vue";
import { display, gridColumns, newDoc } from "../../utils/fields";
import ChildRowDialog from "./ChildRowDialog.vue";

const props = defineProps({
	field: { type: Object, required: true },
	fields: { type: Array, default: () => [] }, // the child DocType's fields
	parent: { type: Object, default: () => ({}) },
	readOnly: { type: Boolean, default: false },
});
const model = defineModel({ type: Array, default: () => [] });
const rows = computed(() => model.value || []);
// child tables shown with every list column (the table scrolls sideways), not Frappe's 10-unit grid:
// the CLAT fee structure follows Finance's fee sheet column for column
const ALL_COLUMNS = new Set(["CLAT Round Fee"]);
const wide = computed(() => ALL_COLUMNS.has(props.field.options));
// a wide table wraps long text (e.g. General/OBC/BC/EWS/PwD/SC/ST) instead of cutting it off
const columns = computed(() => gridColumns(props.fields, wide.value ? Infinity : 10));

const NUMERIC = new Set(["Currency", "Float", "Int", "Percent"]);
const numeric = (c) => NUMERIC.has(c.fieldtype);

const editing = ref(null);
const editingIndex = ref(-1);
const dialogOpen = ref(false);

function open(i) {
	editingIndex.value = i;
	editing.value = { ...rows.value[i] };
	dialogOpen.value = true;
}
function add() {
	editingIndex.value = rows.value.length;
	editing.value = newDoc(props.fields);
	dialogOpen.value = true;
}
function saveRow(row) {
	const next = [...rows.value];
	next[editingIndex.value] = row;
	model.value = next.map((r, i) => ({ ...r, idx: i + 1 }));
}
function remove(i) {
	model.value = rows.value.filter((_, j) => j !== i).map((r, j) => ({ ...r, idx: j + 1 }));
}
</script>
