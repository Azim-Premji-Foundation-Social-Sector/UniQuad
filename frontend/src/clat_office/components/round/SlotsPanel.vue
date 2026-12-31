<template>
	<!-- Interview slots by Excel: download the Slot Sheet, paste the Zoom links, upload, then
	     Assign & Email (at most the configured candidates per slot; same server checks as the desk) -->
	<SectionCard title="Interview Slots" icon="lucide-calendar-clock" :description="`At most ${ov.data?.max_per_slot || '…'} candidates per slot, each slot with its own Zoom link and the waiting room on.`">
		<ErrorMessage v-if="ov.error" :message="ov.error" />
		<div v-if="ov.data" class="grid grid-cols-2 gap-3 sm:grid-cols-4">
			<div v-for="[label, value, warn] in numbers" :key="label" class="rounded-4 p-3" :class="warn ? 'bg-surface-amber-1' : 'bg-surface-gray-1'">
				<div class="text-xs text-ink-gray-5">{{ label }}</div>
				<div class="text-xl-semibold tabular-nums text-ink-gray-9">{{ value }}</div>
			</div>
		</div>
		<p v-if="ov.data?.slots_needed" class="mt-2 text-p-sm text-ink-amber-8">{{ ov.data.slots_needed }} more slot{{ ov.data.slots_needed === 1 ? "" : "s" }} needed for everyone waiting.</p>

		<div class="mt-4 flex flex-wrap gap-2">
			<Button icon-left="lucide-file-spreadsheet" label="1. Download Slot Sheet" :href="officeLinks.slotSheet(round)" />
			<template v-if="canWrite">
				<input ref="file" type="file" class="hidden" accept=".xlsx,.xls,.csv" @change="upload" />
				<Button icon-left="lucide-upload" label="2. Upload filled sheet" :loading="uploading" @click="file.click()" />
				<Button variant="solid" icon-left="lucide-send" :label="candidates.length ? `3. Assign & Email (${candidates.length} selected)` : `3. Assign & Email (${ov.data?.waiting || 0})`" :disabled="!(candidates.length || ov.data?.waiting) || !ov.data?.usable" @click="assign" />
			</template>
			<Button variant="ghost" icon-right="lucide-arrow-right" label="Interview Schedule" :route="{ name: 'report', params: { slug: 'interview-schedule' }, query: { admission_round: round } }" />
		</div>
		<Alert v-if="note" class="mt-3" :theme="note.theme" :title="note.title" :description="note.text" />

		<div v-if="slots.length" class="mt-5 overflow-x-auto">
			<table class="w-full min-w-[640px] text-base">
				<thead class="text-left text-sm text-ink-gray-5">
					<tr><th class="py-2 pr-3 font-normal">Date</th><th class="px-2 py-2 font-normal">Time</th><th class="px-2 py-2 text-right font-normal">Seats used</th><th class="px-2 py-2 font-normal">Meeting</th><th class="py-2 pl-2 font-normal">Waiting room</th><th v-if="canWrite" class="py-2 pl-2" /></tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="s in slots" :key="s.name">
						<td class="py-2 pr-3">{{ fmtDate(s.slot_date) }}</td>
						<td class="px-2 py-2 tabular-nums">{{ (s.from_time || "").slice(0, 5) }}–{{ (s.to_time || "").slice(0, 5) }}</td>
						<td class="px-2 py-2 text-right tabular-nums">{{ s.assigned || 0 }} / {{ s.capacity || "—" }}</td>
						<td class="max-w-[260px] truncate px-2 py-2 text-sm">
							<a v-if="safeHttps(s.meeting_link)" :href="s.meeting_link" target="_blank" rel="noopener noreferrer" class="text-ink-blue-link hover:underline">{{ s.meeting_id || s.meeting_link }}</a>
							<span v-else class="text-ink-amber-7">No link</span>
						</td>
						<td class="py-2 pl-2"><Badge :label="s.waiting_room ? 'On' : 'Not confirmed'" :theme="s.waiting_room ? 'green' : 'amber'" /></td>
						<td v-if="canWrite" class="py-2 pl-2 text-right"><Button size="sm" icon-left="lucide-pencil" label="Edit" @click="edit(s)" /></td>
					</tr>
				</tbody>
			</table>
		</div>
		<p v-else class="mt-4 text-p-sm text-ink-gray-4">No slots yet: download the sheet, add the Zoom links and upload it, or add one here.</p>
		<Button v-if="canWrite" class="mt-3" icon-left="lucide-plus" label="Add slot" @click="edit(null)" />
		<SlotEditDialog v-model:open="editOpen" :round="round" :slot="editing" :max-per-slot="ov.data?.max_per_slot || 8" @saved="onSaved" />
	</SectionCard>
</template>

<script setup>
import { Alert, Badge, Button, dialog, ErrorMessage } from "frappe-ui";
import { computed, ref } from "vue";
import SectionCard from "../common/SectionCard.vue";
import SlotEditDialog from "./SlotEditDialog.vue";
import { fmtDate, safeHttps } from "../../../shared/clat/format";
import { errorMessage } from "../../../shared/clat/notify";
import { useAsync } from "../../composables/useAsync";
import { officeApi, officeLinks } from "../../services/office";

const props = defineProps({
	round: { type: String, required: true },
	slots: { type: Array, default: () => [] }, // the round's interview_slots rows
	canWrite: { type: Boolean, default: false },
	candidates: { type: Array, default: () => [] }, // ticked on the Candidates list: Assign & Email places only them
});
const emit = defineEmits(["changed"]);
const ov = useAsync(() => officeApi.slotOverview(props.round));
const file = ref(null);
const uploading = ref(false);
const note = ref(null);
const editOpen = ref(false);
const editing = ref(null);
function edit(s) {
	editing.value = s;
	editOpen.value = true;
}
function onSaved() {
	ov.reload();
	emit("changed");
}

const numbers = computed(() => {
	const o = ov.data;
	return [
		["Waiting for a slot", o.waiting],
		["Usable slots", `${o.usable} of ${o.slots}`],
		["Free seats", o.free_seats, o.free_seats < o.waiting],
		["Blocked slots", o.no_link + o.no_waiting_room + o.past, o.no_link + o.no_waiting_room > 0],
	];
});

async function upload(event) {
	const f = event.target.files[0];
	event.target.value = "";
	if (!f) return;
	uploading.value = true;
	note.value = null;
	try {
		const r = await officeApi.importSlotSheet(props.round, f);
		note.value = { theme: "green", title: `Slots added: ${r.added}, updated: ${r.updated}${r.skipped ? `, unchanged: ${r.skipped}` : ""}.`, text: `${r.free_seats} free seats for ${r.waiting} waiting.` };
		ov.reload();
		emit("changed");
	} catch (err) {
		note.value = { theme: "red", title: "Nothing was saved. Correct these rows and upload again:", text: errorMessage(err) };
	} finally {
		uploading.value = false;
	}
}

function assign() {
	dialog.confirm({
		title: props.candidates.length
			? `Assign slots to the ${props.candidates.length} selected and email them?`
			: `Assign slots to ${ov.data.waiting} ${ov.data.waiting === 1 ? "candidate" : "candidates"} and email them?`,
		message: "Best rank first, at most the slot's seats each. Every candidate gets the interview mail with their own slot's link, meeting ID and passcode. More than 40 run in the background.",
		confirmLabel: "Assign & Email",
		onConfirm: async () => {
			const r = await officeApi.assignSlots(props.round, true, props.candidates);
			note.value = r.queued
				? { theme: "blue", title: `Started in the background for ${r.candidates} candidates.`, text: "You get a notification when it is done." }
				: {
						theme: r.unassigned ? "amber" : "green",
						title: `${r.assigned} assigned and emailed.`,
						text: [r.unassigned ? `${r.unassigned} still waiting: add more slots.` : "", r.not_waiting ? `${r.not_waiting} selected not waiting for a slot (left as they are).` : ""].filter(Boolean).join(" "),
					};
			ov.reload();
			emit("changed");
		},
	});
}
</script>
