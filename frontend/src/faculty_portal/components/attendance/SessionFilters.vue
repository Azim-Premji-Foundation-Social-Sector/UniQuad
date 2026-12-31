<template>
	<!-- Course / type / date range / status filters of the sessions list (all applied in the browser),
	     the dashboard's pending-task chip and Clear Filters. -->
	<div class="flex flex-col gap-3">
		<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_minmax(0,0.9fr)_minmax(0,0.9fr)_minmax(0,1fr)]">
			<MultiSelect v-model="filters.courses" class="w-full" :options="courseOptions" placeholder="All Courses" aria-label="Course" />
			<MultiSelect
				v-model="filters.types"
				class="w-full"
				:options="typeOptions.map((t) => ({ label: t, value: t }))"
				:placeholder="tab === 'oh' ? 'Office Hours' : 'All Types'"
				:disabled="tab === 'oh' || !typeOptions.length"
				hide-search
				aria-label="Session type"
			/>
			<FormControl v-model="filters.from" type="date" placeholder="From date" aria-label="From date" :max="filters.to || undefined" />
			<FormControl v-model="filters.to" type="date" placeholder="To date" aria-label="To date" :min="filters.from || undefined" />
			<MultiSelect
				v-model="filters.statuses"
				class="w-full"
				:options="STATUS_OPTIONS.map((s) => ({ label: s, value: s }))"
				placeholder="All Status"
				hide-search
				aria-label="Status"
			/>
		</div>
		<div v-if="chips.length || active" class="flex flex-wrap items-center gap-2">
			<span
				v-for="chip in chips"
				:key="chip.key"
				class="inline-flex items-center gap-1 rounded-full bg-fp-accent-soft py-0.5 pl-2.5 pr-1 text-xs-semibold text-fp-accent"
			>
				<span v-if="chip.icon" :class="[chip.icon, 'size-3.5']" aria-hidden="true" />
				{{ chip.label }}
				<button type="button" class="rounded-full p-0.5 hover:bg-fp-accent-mid" :aria-label="`Remove filter ${chip.label}`" @click="chip.clear()">
					<span class="lucide-x size-3" aria-hidden="true" />
				</button>
			</span>
			<Button v-if="active" variant="ghost" size="sm" icon-left="lucide-rotate-ccw" label="Clear Filters" @click="$emit('clear')" />
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button, FormControl, MultiSelect } from "frappe-ui";
import { PENDING_LABELS, STATUS_OPTIONS } from "../../composables/useAttendancePage";
import { formatDate } from "../../utils/format";

const props = defineProps({
	// reactive filters object of useAttendancePage
	filters: { type: Object, required: true },
	// [{ name, label, programme_name }]
	classes: { type: Array, default: () => [] },
	typeOptions: { type: Array, default: () => [] },
	tab: { type: String, default: "att" },
});
defineEmits(["clear"]);

const courseOptions = computed(() => props.classes.map((c) => ({ label: c.label, value: c.name, description: c.programme_name })));
const f = props.filters;
const active = computed(() => !!(f.courses.length || f.types.length || f.statuses.length || f.from || f.to || f.pending));

const chips = computed(() => {
	const out = [];
	if (f.pending) out.push({ key: "pending", icon: "lucide-clipboard-clock", label: PENDING_LABELS[f.pending], clear: () => (f.pending = "") });
	if (f.from || f.to) {
		const label = f.from === f.to ? formatDate(f.from) : `${f.from ? formatDate(f.from) : "…"} – ${f.to ? formatDate(f.to) : "…"}`;
		out.push({ key: "dates", icon: "lucide-calendar", label, clear: () => Object.assign(f, { from: "", to: "" }) });
	}
	return out;
});
</script>
