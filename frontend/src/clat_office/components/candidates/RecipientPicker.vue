<template>
	<!-- Send mail → To: the ticked candidates, plus any found by name / admit card or a whole round;
	     each can be removed. Only candidates the user may see are found (permission-aware list). -->
	<div class="space-y-2">
		<div class="flex flex-wrap items-end gap-2">
			<div ref="box" class="relative min-w-[16rem] flex-1">
				<div class="mb-1 text-xs text-ink-gray-5">To</div>
				<input
					v-model="q"
					:disabled="disabled || full"
					class="w-full rounded-4 border border-outline-gray-2 bg-surface-gray-2 px-2 py-1.5 text-base"
					:placeholder="full ? `At most ${max} candidates in one send` : 'Add a candidate: name or admit card'"
					aria-label="Add a candidate"
					role="combobox"
					:aria-expanded="showResults"
					aria-controls="recipient-results"
					@focus="focused = true"
					@keydown.down.prevent="move(1)"
					@keydown.up.prevent="move(-1)"
					@keydown.enter.prevent="pickActive"
					@keydown.esc="focused = false"
				/>
				<ul
					v-if="showResults"
					id="recipient-results"
					role="listbox"
					class="absolute z-20 mt-1 max-h-64 w-full overflow-y-auto rounded-4 border border-outline-gray-2 bg-surface-base py-1 shadow-lg"
				>
					<li v-if="searching && !results.length" class="px-3 py-2 text-p-sm text-ink-gray-5">Searching…</li>
					<li v-else-if="searchError" class="px-3 py-2 text-p-sm text-ink-red-4">{{ searchError }}</li>
					<li v-else-if="!results.length" class="px-3 py-2 text-p-sm text-ink-gray-5">No candidate matches “{{ q.trim() }}”.</li>
					<li
						v-for="(r, i) in results"
						:key="r.name"
						role="option"
						:aria-selected="i === active"
						class="flex cursor-pointer items-center gap-2 px-3 py-1.5 text-sm"
						:class="i === active ? 'bg-surface-gray-2' : 'hover:bg-surface-gray-1'"
						@mousedown.prevent.stop="toggle(r)"
						@mouseenter="active = i"
					>
						<span class="size-4 shrink-0" :class="picked.has(r.name) ? 'lucide-check text-ink-green-3' : 'lucide-plus text-ink-gray-5'" aria-hidden="true" />
						<span class="min-w-0 flex-1 truncate">{{ r.candidate_name }} <span class="text-ink-gray-5">· {{ r.admit_card_number || r.name }}</span></span>
						<span v-if="!r.email" class="shrink-0 text-xs text-ink-amber-3">no email</span>
					</li>
				</ul>
			</div>
			<div class="w-full sm:w-auto">
				<RoundSelect v-model="round" label="Or a whole round" :all-option="false" :disabled="disabled" />
			</div>
			<Button :disabled="disabled || !round || full" :loading="addingRound" icon-left="lucide-users" label="Add all" @click="addRound" />
		</div>

		<div class="flex flex-wrap items-center gap-1.5 rounded-4 border border-outline-gray-1 bg-surface-gray-1 p-2" :class="names.length ? 'max-h-28 overflow-y-auto' : ''">
			<span v-if="!names.length" class="px-1 text-p-sm text-ink-gray-5">No candidates yet. Tick them on the list, or add them here.</span>
			<span v-for="n in shown" :key="n" class="inline-flex max-w-full items-center gap-1 rounded-full bg-surface-base py-0.5 pl-2.5 pr-1 text-xs text-ink-gray-8 shadow-sm">
				<span class="truncate">{{ labels[n] || n }}</span>
				<button type="button" class="rounded-full p-0.5 text-ink-gray-5 hover:bg-surface-gray-3 hover:text-ink-gray-9" :disabled="disabled" :aria-label="`Remove ${labels[n] || n}`" @click="remove(n)">
					<span class="lucide-x block size-3" aria-hidden="true" />
				</button>
			</span>
			<button v-if="names.length > shown.length" type="button" class="px-1 text-xs text-ink-blue-link hover:underline" @click="showAll = true">
				and {{ names.length - shown.length }} more
			</button>
			<button v-if="names.length" type="button" class="ml-auto px-1 text-xs text-ink-gray-6 hover:underline" :disabled="disabled" @click="clear">Remove all</button>
		</div>
		<p v-if="note" class="text-xs text-ink-amber-3">{{ note }}</p>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import { officeApi } from "../../services/office";
import RoundSelect from "../common/RoundSelect.vue";

const props = defineProps({
	max: { type: Number, default: 1000 }, // bulk_mail.MAX_CANDIDATES
	disabled: { type: Boolean, default: false },
});
const names = defineModel({ type: Array, default: () => [] }); // candidate IDs
const labels = defineModel("labels", { type: Object, default: () => ({}) }); // ID -> "Name (admit card)"

const picked = computed(() => new Set(names.value));
const full = computed(() => names.value.length >= props.max);
const note = ref("");
const showAll = ref(false);
const shown = computed(() => (showAll.value ? names.value : names.value.slice(0, 60)));

const remember = (rows) => {
	const next = { ...labels.value };
	for (const r of rows) next[r.name] = `${r.candidate_name} (${r.admit_card_number || r.name})`;
	labels.value = next;
};
function add(list) {
	note.value = "";
	const merged = [...new Set([...names.value, ...list])];
	if (merged.length > props.max) note.value = `Only the first ${props.max} candidates were added: one send can go to at most ${props.max}.`;
	names.value = merged.slice(0, props.max);
}
const remove = (n) => {
	note.value = "";
	names.value = names.value.filter((x) => x !== n);
};
const clear = () => {
	note.value = "";
	names.value = [];
	showAll.value = false;
};

// search: digits → admit card, otherwise name (as the Candidates list's search)
const q = ref("");
const focused = ref(false);
const results = ref([]);
const searching = ref(false);
const searchError = ref("");
const active = ref(0);
const box = ref(null);
const showResults = computed(() => focused.value && q.value.trim().length > 0);
const FIELDS = ["name", "candidate_name", "admit_card_number", "email"];
let timer;
let seq = 0;
watch(q, (text) => {
	clearTimeout(timer);
	const t = text.trim();
	// drop the last search's results at once: Enter must never pick a row for older text
	const mine = ++seq;
	results.value = [];
	searchError.value = "";
	searching.value = !!t;
	if (!t) return;
	timer = setTimeout(async () => {
		try {
			const filters = /^\d+$/.test(t) ? { admit_card_number: ["like", `${t}%`] } : { candidate_name: ["like", `%${t}%`] };
			const res = await officeApi.candidates({ fields: FIELDS, filters, orderBy: "clat_rank asc", limit: 20 });
			if (mine !== seq) return;
			results.value = res.rows;
			active.value = 0;
		} catch (err) {
			if (mine === seq) searchError.value = errorMessage(err);
		} finally {
			if (mine === seq) searching.value = false;
		}
	}, 250);
});
function toggle(r) {
	if (picked.value.has(r.name)) remove(r.name);
	else {
		remember([r]);
		add([r.name]);
	}
	q.value = ""; // closes the list (it would cover the chips); the cursor stays for the next name
}
function move(step) {
	if (!results.value.length) return;
	active.value = (active.value + step + results.value.length) % results.value.length;
}
function pickActive() {
	const r = results.value[active.value];
	if (r) toggle(r);
}
// (a picked row is removed from the page at once, so its mousedown is stopped before it gets here)
const outside = (e) => {
	if (box.value && !box.value.contains(e.target)) focused.value = false;
};
onMounted(() => document.addEventListener("mousedown", outside));
onBeforeUnmount(() => {
	document.removeEventListener("mousedown", outside);
	clearTimeout(timer);
});

// a whole round
const round = ref("");
const addingRound = ref(false);
async function addRound() {
	addingRound.value = true;
	note.value = "";
	try {
		const room = props.max - names.value.length;
		const res = await officeApi.candidates({ fields: FIELDS, filters: { admission_round: round.value }, orderBy: "clat_rank asc", limit: props.max });
		remember(res.rows);
		const fresh = res.rows.map((r) => r.name).filter((n) => !picked.value.has(n));
		add(fresh);
		if (!res.rows.length) note.value = "This round has no candidates you can see.";
		else if (fresh.length > room) note.value = `Only ${room} of the round's candidates were added: one send can go to at most ${props.max}.`;
	} catch (err) {
		note.value = errorMessage(err);
	} finally {
		addingRound.value = false;
	}
}
</script>
