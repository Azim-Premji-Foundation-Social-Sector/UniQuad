<template>
	<!-- Candidates list → Interview slots: the round's slot sheet (download / upload) and Assign & Email,
	     for the round in the filter; ticked candidates limit Assign & Email to them -->
	<Dialog v-model:open="open" :title="names.length ? `Interview slots · ${names.length} selected` : 'Interview slots'" size="4xl">
		<div class="space-y-4">
			<RoundSelect v-model="round" label="Round" />
			<p v-if="!round" class="text-p-sm text-ink-gray-5">Choose the round to work on its interview slots.</p>
			<p v-else-if="names.length" class="text-p-sm text-ink-gray-6">
				Assign &amp; Email places only the {{ names.length }} candidates ticked on the list (those waiting for a slot); untick them to assign everyone waiting in the round.
			</p>
			<Skeleton v-if="round && !slots.data" class="h-32 w-full" />
			<SlotsPanel v-else-if="round" :key="round" :round="round" :slots="slots.data.interview_slots || []" :can-write="can('round_write')" :candidates="names" @changed="changed" />
		</div>
	</Dialog>
</template>

<script setup>
import { Dialog, Skeleton } from "frappe-ui";
import { ref, watch } from "vue";
import RoundSelect from "../common/RoundSelect.vue";
import SlotsPanel from "../round/SlotsPanel.vue";
import { useAsync } from "../../composables/useAsync";
import { officeApi } from "../../services/office";
import { can } from "../../stores/session";

const props = defineProps({
	names: { type: Array, default: () => [] }, // ticked candidates
	initialRound: { type: String, default: "" }, // the list's round filter
});
const emit = defineEmits(["done"]);
const open = defineModel("open", { type: Boolean, default: false });
const round = ref(props.initialRound);
const slots = useAsync(() => (round.value ? officeApi.round(round.value) : Promise.resolve(null)));
watch(open, (o) => {
	if (o) round.value = props.initialRound || round.value;
});
watch(round, () => slots.reload());
function changed() {
	slots.reload();
	emit("done");
}
</script>
