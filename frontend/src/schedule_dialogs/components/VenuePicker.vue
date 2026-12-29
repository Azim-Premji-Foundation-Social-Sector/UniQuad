<template>
	<!-- Venue of one time slot. While open, each active venue shows whether it
	     is free on the slot's dates (venue_availability.py). -->
	<LinkCombobox
		:model-value="modelValue"
		doctype="Venue Master"
		:filters="{ is_active: 1 }"
		placeholder="Venue (optional)"
		icon="lucide-map-pin"
		:aria-label="ariaLabel"
		@update:model-value="(v) => emit('update:modelValue', v)"
		@open="(o) => o && load()"
	>
		<template #item-suffix="{ item }">
			<Badge v-if="badge(item.value)" v-bind="badge(item.value)" size="sm" :title="badge(item.value).title" />
		</template>
	</LinkCombobox>
</template>

<script setup>
import { inject, reactive } from "vue";
import { Badge } from "frappe-ui";
import { plural } from "../format.js";
import LinkCombobox from "./LinkCombobox.vue";

const props = defineProps({
	modelValue: { type: String, default: "" },
	args: { type: Object, default: null }, // schedule of this slot, or null while incomplete
	ariaLabel: { type: String, default: "Venue" },
});
const emit = defineEmits(["update:modelValue"]);

/** (args) => Promise<{ total, venues: { name: { clashes, reason } } }>, cached per dialog */
const checkVenues = inject("checkVenues");
const state = reactive({ key: "", loading: false, res: null });

async function load() {
	const key = props.args ? JSON.stringify(props.args) : "";
	if (key === state.key && (state.res || state.loading)) return;
	Object.assign(state, { key, loading: !!key, res: null });
	if (!key) return;
	try {
		const res = await checkVenues(props.args);
		if (state.key === key) Object.assign(state, { loading: false, res });
	} catch {
		if (state.key === key) Object.assign(state, { loading: false, key: "" }); // no badges; the next open retries
	}
}

function badge(venue) {
	if (state.loading) return { label: "Checking…", theme: "gray" };
	const res = state.res;
	if (!res?.total || !venue) return null;
	const hit = res.venues[venue];
	if (!hit) {
		return { label: "Available", theme: "green", title: res.total === 1 ? "Free on this date" : `Free on all ${res.total} dates` };
	}
	const full = hit.clashes >= res.total;
	return {
		label: full ? "Booked" : `Booked ${hit.clashes}/${res.total}`,
		theme: full ? "red" : "amber",
		title: full
			? `Booked on ${res.total === 1 ? "this date" : `all ${plural(res.total, "date")}`}. First: ${hit.reason}`
			: `Booked on ${hit.clashes} of ${plural(res.total, "date")}. First: ${hit.reason}`,
	};
}
</script>
