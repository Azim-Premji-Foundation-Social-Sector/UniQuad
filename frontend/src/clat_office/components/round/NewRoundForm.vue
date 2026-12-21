<template>
	<!-- A new allotment-list round, made from the import dialog: fixed dates copied from the latest round
	     of the same programme (officeApi.createRound); dates from D as "Fill dates from D"; fees and
	     verifier teams come from the programme -->
	<div class="space-y-3 rounded-5 border border-outline-gray-2 p-3">
		<div class="grid gap-3 sm:grid-cols-2">
			<FormControl v-model="v.clat_programme" type="select" label="Programme *" :options="programmes" />
			<FormControl v-model="v.allotment_list" type="select" label="Allotment list *" :options="LISTS" />
			<FormControl v-model="v.clat_year" type="number" label="CLAT year *" />
			<FormControl v-model="v.list_published_on" type="datetime-local" label="List published on (D) *" />
		</div>
		<p class="text-p-sm text-ink-gray-6">
			Round: <b>{{ title }}</b>. The reporting / Class XII dates are copied from the latest {{ v.clat_programme || "" }} round; the
			form, verification and fee dates are filled from D. Fees and verifier teams come from the programme.
			Check them on the round afterwards.
		</p>
		<p v-if="!programmes.length" class="text-p-sm text-ink-red-4">No programme is enabled. Add one under Programmes first.</p>
		<ErrorMessage v-if="error" :message="error" />
		<div class="flex gap-2">
			<Button variant="solid" icon-left="lucide-plus" label="Create round" :loading="busy" :disabled="!ready" @click="create" />
			<Button label="Cancel" @click="$emit('cancel')" />
		</div>
	</div>
</template>

<script setup>
import { Button, ErrorMessage, FormControl, toast } from "frappe-ui";
import { computed, reactive, ref } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import { officeApi } from "../../services/office";
import { loadBoot, session } from "../../stores/session";
import { fillDatesFromD } from "../../utils/roundDates";

const emit = defineEmits(["created", "cancel"]);
const LISTS = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Special"];
const latestYear = Math.max(...(session.boot.rounds || []).map((r) => Number(r.clat_year) || 0), new Date().getFullYear());
const now = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
// enabled CLAT Programmes (boot lists enabled ones first)
const programmes = computed(() => (session.boot.programmes || []).filter((p) => p.enabled).map((p) => ({ label: p.name, value: p.name })));
const v = reactive({ clat_programme: programmes.value[0]?.value || "", allotment_list: "First", clat_year: String(latestYear), list_published_on: now });
const busy = ref(false);
const error = ref("");
const title = computed(() => `CLAT ${v.clat_year} - ${v.clat_programme} - ${v.allotment_list} List`);
const ready = computed(() => v.clat_programme && v.allotment_list && /^\d{4}$/.test(String(v.clat_year)) && v.list_published_on);

async function create() {
	busy.value = true;
	error.value = "";
	try {
		const doc = await officeApi.createRound(
			{
				round_title: title.value,
				clat_programme: v.clat_programme,
				allotment_list: v.allotment_list,
				clat_year: Number(v.clat_year),
				list_published_on: `${v.list_published_on.replace("T", " ")}:00`.slice(0, 19),
			},
			(d) => fillDatesFromD(d) || {},
		);
		await loadBoot(); // the round pickers list it
		toast.success(`Round "${doc.name}" created.`);
		emit("created", doc.name);
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}
</script>
