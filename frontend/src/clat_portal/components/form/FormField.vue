<template>
	<!-- One form field. Locked fields come from the CLAT allotment list: shown, never sent back. -->
	<DistrictField v-if="type === 'district'" :locked="locked" @changed="(f) => emit('changed', f)" />
	<div v-else :class="type === 'textarea' || WIDE_FIELDS.has(name) ? 'sm:col-span-2' : ''" :data-error="portal.errors[name] ? 1 : undefined">
		<FormControl
			:model-value="portal.draft[name]"
			:type="controlType"
			:label="label"
			:required="required && !locked"
			:disabled="locked"
			:options="options || undefined"
			:placeholder="type === 'select' ? 'Select...' : type === 'combobox' ? 'Type to search…' : undefined"
			:description="description"
			:error="portal.errors[name] || undefined"
			:inputmode="rule.inputmode"
			:maxlength="rule.maxlength"
			:title="locked ? 'From your CLAT record. Write to the admissions office to correct it.' : undefined"
			@update:model-value="update"
			@blur="check"
		/>
		<!-- a locked field: ask the Admissions Office to open it (Change requests tab) -->
		<p v-if="locked && change" class="mt-1 text-xs">
			<span v-if="change.pending" class="text-ink-amber-4">Change requested: waiting for the Admissions Office</span>
			<RouterLink v-else-if="canRequest" :to="{ name: 'requests', query: { field: name } }" class="font-medium text-clat-accent hover:underline">
				Request a change
			</RouterLink>
		</p>
	</div>
</template>

<script setup>
import { FormControl } from "frappe-ui";
import { computed } from "vue";
import { fieldHint, WIDE_FIELDS } from "../../config/schema";
import DistrictField from "./DistrictField.vue";
import { lockedFields, portal } from "../../stores/portal";
import { cleanInput, FIELD_RULES, fieldError, ID_RULES, isRequired } from "../../utils/formRules";

const props = defineProps({
	// one schema entry: [fieldname, label, type, options, required]
	field: { type: Array, required: true },
	locked: { type: Boolean, default: false },
});
const emit = defineEmits(["changed"]);

const name = computed(() => props.field[0]);
const label = computed(() => props.field[1]);
const type = computed(() => props.field[2]);
const options = computed(() => props.field[3]);
// the same rule as the submit check (parents / guardian / LL.M. answers decide some)
const required = computed(() => isRequired(props.field[4], portal.draft));
const controlType = computed(() => (type.value === "number" ? "text" : type.value));
const rule = computed(() => {
	const r = FIELD_RULES[name.value] || {};
	if (name.value !== "id_proof_number") return r;
	// the photo ID number's length and keyboard follow the ID chosen
	const id = ID_RULES[portal.draft.id_proof_type];
	return { ...r, maxlength: id ? id[2] + 4 : 20, inputmode: id?.[3] ? "numeric" : "text" };
});
// this field among the ones the candidate may ask to change (portal data: field_changes)
const change = computed(() => portal.state?.field_changes?.fields.find((f) => f.field === name.value));
const canRequest = computed(() => !!portal.state?.field_changes?.can_request);
const description = computed(() => {
	if (props.locked) return "From your CLAT record";
	return fieldHint(name.value, portal.state) || undefined;
});

function check() {
	const msg = fieldError(name.value, portal.draft, lockedFields());
	if (msg) portal.errors[name.value] = msg;
	else if (portal.errors[name.value] && portal.errors[name.value] !== "Required") delete portal.errors[name.value];
}
function update(value) {
	portal.draft[name.value] = cleanInput(name.value, value);
	if (portal.errors[name.value]) {
		// clear the message once it is right
		if (portal.errors[name.value] === "Required" && String(portal.draft[name.value] ?? "").trim()) delete portal.errors[name.value];
		else check();
	}
	if (["select", "combobox", "date"].includes(type.value)) check();
	emit("changed", name.value);
}
</script>
