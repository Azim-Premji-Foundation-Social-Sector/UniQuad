<template>
	<!-- Candidates page → Download: a round's candidates (master sheet) or the blank allotment-list sheet -->
	<Dialog v-model:open="open" title="Download" size="lg">
		<div class="space-y-4">
			<RoundSelect v-model="round" label="Round" />
			<div class="flex flex-wrap gap-2">
				<Button variant="solid" icon-left="lucide-file-spreadsheet" label="Candidates of this round (master sheet)" :disabled="!round" :href="round ? recordLinks.masterSheet(round) : undefined" />
				<Button icon-left="lucide-file-down" label="Blank allotment list (sample sheet)" :href="recordLinks.allotmentTemplate" />
			</div>
			<p class="text-p-sm text-ink-gray-5">
				The master sheet lists every candidate of the round with their details, documents, interview and fee. The sample sheet has the
				Consortium columns for Import allotment list.
			</p>
		</div>
	</Dialog>
</template>

<script setup>
import { Button, Dialog } from "frappe-ui";
import { ref, watch } from "vue";
import RoundSelect from "../common/RoundSelect.vue";
import { recordLinks } from "../../services/records";

const props = defineProps({ initialRound: { type: String, default: "" } }); // the list's round filter
const open = defineModel("open", { type: Boolean, default: false });
const round = ref(props.initialRound);
watch(open, (o) => o && (round.value = props.initialRound || round.value));
</script>
