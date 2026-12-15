<template>
	<!-- Import Allotment List (the round's import_allotment; checks round write + candidate create). From the
	     round page the round is fixed; from the Candidates page the office picks it here. -->
	<Dialog v-model:open="open" title="Import Allotment List" size="xl">
		<div class="space-y-4">
			<div v-if="chooseRound" class="space-y-2">
				<div class="flex flex-wrap items-end gap-2">
					<RoundSelect v-model="target" label="Import into round *" :all-option="false" />
					<Button v-if="!creating && can('round_create')" icon-left="lucide-plus" label="New round" @click="creating = true" />
				</div>
				<NewRoundForm v-if="creating" @created="(n) => ((target = n), (creating = false))" @cancel="creating = false" />
				<p v-else-if="!target" class="text-xs text-ink-red-4">Choose the round the allotment list is for, or create a new one.</p>
			</div>
			<p class="text-p-sm text-ink-gray-6">
				CSV or Excel with the Consortium columns: Admit Card Number, Application No, Name, Gender, Mobile Number, Alternate Number, Email Id,
				Counselling Fee Paid, Rank, Category, Alloted Category, Horizontal Category, candidate Status, Confirmation Fee.
				Candidates are matched on Admit Card Number; importing again updates them.
			</p>
			<Button icon-left="lucide-download" label="Download sample sheet" :href="recordLinks.allotmentTemplate" />
			<div>
				<input ref="pick" type="file" accept=".csv,.xlsx,.xls" class="hidden" @change="(e) => (file = e.target.files?.[0] || null)" />
				<Button icon-left="lucide-paperclip" :label="file ? 'Change file' : 'Choose file'" @click="pick?.click()" />
				<span v-if="file" class="ml-2 text-sm text-ink-gray-7">{{ file.name }}</span>
			</div>
			<FormControl v-model="updateExisting" type="checkbox" label="Update candidates already in this round" />
			<ErrorMessage v-if="error" :message="error" />

			<div v-if="result" class="rounded-5 border border-outline-gray-2 p-3 text-p-sm">
				<p v-if="result.queued">{{ result.rows }} rows are importing in the background. You'll get a notification when it's done.</p>
				<template v-else>
					<p class="text-ink-gray-9">Created {{ result.created || 0 }}, updated {{ result.updated || 0 }}, skipped {{ result.skipped || 0 }}.</p>
					<ul v-if="result.errors?.length" class="mt-2 space-y-1 text-ink-red-4">
						<li v-for="e in result.errors" :key="`e${e.row}`">Row {{ e.row }}: {{ e.error }}</li>
					</ul>
					<ul v-if="result.warnings?.length" class="mt-2 space-y-1 text-ink-amber-4">
						<li v-for="w in result.warnings" :key="`w${w.row}`">Row {{ w.row }}: {{ w.warning }}</li>
					</ul>
				</template>
			</div>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Close" @click="open = false" />
				<Button variant="solid" icon-left="lucide-upload" label="Import" :loading="busy" :disabled="!file || !target" @click="run" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog, ErrorMessage, FormControl } from "frappe-ui";
import { ref, watch } from "vue";
import RoundSelect from "../common/RoundSelect.vue";
import NewRoundForm from "./NewRoundForm.vue";
import { can } from "../../stores/session";
import { errorMessage } from "../../../shared/clat/notify";
import { recordLinks, recordsApi } from "../../services/records";

const props = defineProps({
	round: { type: String, default: "" }, // the round to import into (fixed unless chooseRound)
	chooseRound: { type: Boolean, default: false }, // Candidates page: the office picks the round
});
const emit = defineEmits(["done"]);
const open = defineModel("open", { type: Boolean, default: false });
const pick = ref(null);
const file = ref(null);
const updateExisting = ref(true);
const busy = ref(false);
const error = ref("");
const result = ref(null);

const target = ref(props.round);
const creating = ref(false);
watch(open, (o) => o && ((file.value = null), (error.value = ""), (result.value = null), (target.value = props.round), (creating.value = false)));

async function run() {
	busy.value = true;
	error.value = "";
	try {
		result.value = await recordsApi.importAllotment(target.value, file.value, updateExisting.value);
		file.value = null;
		emit("done");
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}
</script>
