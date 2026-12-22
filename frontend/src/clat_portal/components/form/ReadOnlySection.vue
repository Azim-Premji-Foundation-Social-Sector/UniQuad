<template>
	<!-- A submitted / closed form section: label | value; empty optional fields on one line -->
	<div class="border-t border-outline-gray-1 pt-4 first:border-t-0 first:pt-0">
		<h3 class="mb-2 text-lg-semibold text-ink-gray-9">{{ title }}</h3>
		<dl v-if="filled.length" class="grid gap-x-10 gap-y-3 sm:grid-cols-2">
			<div v-for="row in filled" :key="row.name" class="min-w-0">
				<dt class="text-xs text-ink-gray-5">{{ row.label }}</dt>
				<dd class="break-words text-base text-ink-gray-8">{{ row.value }}</dd>
				<dd v-if="fieldHint(row.name, portal.state)" class="text-xs text-ink-gray-5">{{ fieldHint(row.name, portal.state) }}</dd>
			</div>
		</dl>
		<p v-if="empty.length" class="mt-2 text-p-sm text-ink-gray-5">
			<template v-if="filled.length">Not filled: {{ empty.join(" · ") }}</template>
			<template v-else>Nothing filled in this section.</template>
		</p>
		<p v-if="disclaimer" class="mt-2 text-p-sm text-purple-700">{{ disclaimer }}</p>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { fieldHint } from "../../config/schema";
import { portal } from "../../stores/portal";
import { fmtDate } from "../../../shared/clat/format";

const props = defineProps({
	title: { type: String, required: true },
	fields: { type: Array, required: true }, // schema entries [fieldname, label, type, ...]
	values: { type: Object, required: true }, // the candidate record
	disclaimer: { type: String, default: "" }, // shown in purple under the section
});
const shown = (type, v) => {
	if (type === "number" && !v) return "";
	if (type === "date" && v) return fmtDate(v);
	return String(v ?? "").trim();
};
const rows = computed(() => props.fields.map(([name, label, type]) => ({ name, label, value: shown(type, props.values[name]) })));
const filled = computed(() => rows.value.filter((r) => r.value));
const empty = computed(() => rows.value.filter((r) => !r.value).map((r) => r.label));
</script>
