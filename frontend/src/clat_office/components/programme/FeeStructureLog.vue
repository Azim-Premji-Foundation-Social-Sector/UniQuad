<template>
	<!-- Programme page (save bar): a button that opens the Fee Structure log in a popup: who changed it,
	     when, the row and the amounts typed (old → new), and the candidate fee recalculations after it.
	     Read from the programme's saved versions; nothing is editable. -->
	<Button icon-left="lucide-history" label="Fee Structure log" @click="openLog" />
	<Dialog v-model:open="open" title="Fee Structure log" size="2xl">
		<div class="mb-2 flex items-center justify-between gap-2">
			<p class="text-p-sm text-ink-gray-5">{{ programme }}: saved changes, newest first.</p>
			<Button size="sm" variant="ghost" icon="lucide-refresh-cw" aria-label="Refresh the log" :loading="loading" @click="load" />
		</div>
		<ErrorMessage v-if="error" :message="error" />
		<div v-else-if="loading && !entries.length" class="space-y-2" aria-hidden="true">
			<Skeleton class="h-4 w-64" />
			<Skeleton class="h-4 w-96 max-w-full" />
		</div>
		<p v-else-if="!entries.length" class="text-p-sm text-ink-gray-5">No changes yet. Changes saved from now on are listed here.</p>
		<ol v-else class="max-h-[60vh] divide-y divide-outline-gray-1 overflow-y-auto pr-1">
			<li v-for="(e, k) in entries" :key="k" class="py-2.5 first:pt-0">
				<div class="flex flex-wrap items-baseline gap-x-2 text-p-sm">
					<span class="font-medium text-ink-gray-8">{{ e.by || e.user }}</span>
					<span class="text-ink-gray-5">{{ fmtDT(e.at) }}</span>
				</div>
				<p v-if="e.kind === 'recalc'" class="mt-0.5 text-p-sm text-ink-gray-6">{{ e.text }}</p>
				<ul v-else class="mt-1 space-y-1">
					<li v-for="(r, j) in e.rows" :key="j" class="flex flex-wrap items-baseline gap-x-2 gap-y-0.5 text-p-sm">
						<Badge :theme="THEME[r.action]" :label="LABEL[r.action]" />
						<span class="font-medium text-ink-gray-8">{{ r.label }}</span>
						<span v-for="c in r.changes || []" :key="c.field" class="text-ink-gray-6">
							{{ c.label }} <span class="tabular-nums">{{ val(c, c.old) }}</span> → <span class="tabular-nums font-medium text-ink-gray-9">{{ val(c, c.new) }}</span>
						</span>
					</li>
				</ul>
			</li>
		</ol>
	</Dialog>
</template>

<script setup>
import { Badge, Button, Dialog, ErrorMessage, Skeleton } from "frappe-ui";
import { ref } from "vue";
import { fmtDT, money } from "../../../shared/clat/format";
import { errorMessage } from "../../../shared/clat/notify";
import { officeApi } from "../../services/office";

const props = defineProps({ programme: { type: String, required: true } });
const THEME = { changed: "orange", added: "green", removed: "red" };
const LABEL = { changed: "Changed", added: "Added", removed: "Removed" };
const open = ref(false);
const entries = ref([]);
const loading = ref(false);
const error = ref("");
const val = (c, v) => (c.text ? v || "—" : money(v));

async function load() {
	loading.value = true;
	error.value = "";
	try {
		entries.value = (await officeApi.feeStructureLog(props.programme)) || [];
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		loading.value = false;
	}
}
// loaded each time it opens, so a save (and the recalculation after it) shows without a page reload
function openLog() {
	open.value = true;
	load();
}
</script>
