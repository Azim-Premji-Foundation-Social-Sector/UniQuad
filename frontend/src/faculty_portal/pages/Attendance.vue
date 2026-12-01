<template>
	<div class="fp-stack">
		<PageHeader title="Attendance" description="Mark attendance and class participation for your sessions.">
			<template v-if="terms.length > 1" #actions>
				<Select v-model="ap.term.value" class="w-60" :options="termOptions" placeholder="All terms" aria-label="Term" />
			</template>
		</PageHeader>

		<PageSkeleton v-if="ap.page.loading && !ap.page.data" />
		<LoadError v-else-if="ap.page.error && !ap.page.data" what="attendance sessions" :error="ap.page.error" :loading="ap.page.loading" @retry="ap.page.reload()" />
		<template v-else>
			<TodaySessions :courses="ap.todaysCourses.value" @open="(s) => openSession(s)" />
			<AttendanceStats :stats="ap.stats.value" @drill="(k) => (drill = k)" />

			<SectionCard title="Attendance Sessions" icon="lucide-calendar-range" flush>
				<div class="border-b border-fp-border px-3 pt-2 sm:px-5">
					<div class="-mb-px flex gap-1 overflow-x-auto" role="tablist" aria-label="Session lists">
						<button
							v-for="t in tabs"
							:key="t.value"
							type="button"
							role="tab"
							:aria-selected="ap.tab.value === t.value"
							class="flex shrink-0 items-center gap-1.5 border-b-2 px-3 py-2.5 text-sm-medium"
							:class="ap.tab.value === t.value ? 'border-fp-accent text-fp-accent' : 'border-transparent text-ink-gray-6 hover:text-ink-gray-9'"
							@click="selectTab(t.value)"
						>
							<span :class="[t.icon, 'size-4']" aria-hidden="true" />{{ t.label }}
							<span v-if="t.count" class="rounded-full bg-fp-danger px-1.5 text-[10px] font-bold leading-4 text-fp-on-accent">{{ t.count }}</span>
						</button>
					</div>
				</div>
				<div class="fp-card-pad">
					<CondonationPanel v-if="ap.tab.value === 'condonation'" :list="condonation" @changed="ap.page.reload()" />
					<template v-else>
						<SessionFilters :filters="ap.filters" :classes="ap.classes.value" :type-options="ap.typeOptions.value" :tab="ap.tab.value" @clear="ap.clearFilters()" />
						<div class="mt-4">
							<SessionsTable
								:rows="ap.visible.value"
								:count="ap.filtered.value.length"
								:total="ap.termSessions.value.length"
								:page="ap.pageNo.value"
								:pages="ap.pages.value"
								:tab="ap.tab.value"
								:sort="ap.sort"
								:highlight="highlight"
								@open="(s) => openSession(s, { tab: ap.tab.value === 'att' ? 'att' : 'cp' })"
								@sort="ap.toggleSort"
								@page="(p) => (ap.pageNo.value = p)"
								@clear="ap.clearFilters()"
							/>
						</div>
					</template>
				</div>
			</SectionCard>
		</template>

		<MarkDialog :m="mark" :siblings="siblings" @request-close="requestClose" @save="save" @switch="switchSession" @rfid="onRfid" />
		<DrillDialog :kind="drill" :sessions="ap.termSessions.value" @close="drill = ''" @open="openFromDrill" />
	</div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Select, dialog } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import SectionCard from "../components/common/SectionCard.vue";
import TodaySessions from "../components/attendance/TodaySessions.vue";
import AttendanceStats from "../components/attendance/AttendanceStats.vue";
import SessionFilters from "../components/attendance/SessionFilters.vue";
import SessionsTable from "../components/attendance/SessionsTable.vue";
import MarkDialog from "../components/attendance/MarkDialog.vue";
import DrillDialog from "../components/attendance/DrillDialog.vue";
import CondonationPanel from "../components/attendance/CondonationPanel.vue";
import { useAttendancePage } from "../composables/useAttendancePage";
import { useAttendanceMark } from "../composables/useAttendanceMark";
import { loadNotifications } from "../composables/useNotifications";
import { attendanceApi } from "../services/attendance";
import { notify } from "../utils/notify";

const route = useRoute();
const router = useRouter();
const ap = useAttendancePage();
const mark = useAttendanceMark();
const condonation = attendanceApi.condonation();
const drill = ref("");
const highlight = ref("");
// Opened from the dashboard (?mark=…&from=dashboard): closing goes back there
const fromDashboard = route.query.from === "dashboard";

const terms = computed(() => ap.page.data?.terms || []);
const termOptions = computed(() => [{ label: "All terms", value: "" }, ...terms.value.map((t) => ({ label: t.label, value: t.key }))]);
const tabs = computed(() => [
	{ value: "att", label: "Attendance", icon: "lucide-user-check" },
	{ value: "cp", label: "Class Participants", icon: "lucide-users" },
	{ value: "oh", label: "OH", icon: "lucide-clock" },
	{ value: "condonation", label: "Condonation", icon: "lucide-file-pen-line", count: ap.page.data?.condonation_pending || 0 },
]);

function selectTab(value) {
	ap.setTab(value);
	if (value === "condonation" && !condonation.data && !condonation.loading) condonation.reload();
}
if (ap.tab.value === "condonation") condonation.reload();
// A link to this page while it is open (the bell's condonation notice, the sidebar) changes only
// the address: follow its tab.
watch(
	() => route.query.tab,
	(value) => {
		const want = ["cp", "oh", "condonation"].includes(value) ? value : "att";
		if (want !== ap.tab.value) selectTab(want);
	},
);

// Sessions of the same class and kind on the same day: the dialog's session strip
const siblings = computed(() => {
	const r = mark.state.row;
	if (!r) return [];
	return ap.sessions.value
		.filter((s) => s.class_name === r.class_name && s.category === r.category && s.session_date === r.session_date)
		.sort((a, b) => a.from_time_sort.localeCompare(b.from_time_sort));
});

// ── Opening / closing the dialog (kept in the address bar as ?mark=, so Back closes it) ──
function openSession(row, opts = {}) {
	mark.openSession(row, opts);
	if (route.query.mark !== row.name) {
		router.push({ query: { ...route.query, mark: row.name } });
		pushedMark = true;
	}
}
// Whether this page added the ?mark= history entry (then closing steps back over it)
let pushedMark = false;
function openFromDrill(row) {
	drill.value = "";
	openSession(row);
}
function confirmDiscard(then) {
	if (!mark.dirty.value) return then();
	dialog.confirm({
		title: "Discard changes?",
		message: "Attendance or marks you changed are not saved yet.",
		confirmLabel: "Discard",
		onConfirm: () => then(),
	});
}
function finishClose() {
	mark.close();
	if (fromDashboard) return router.replace({ name: "dashboard" });
	if (route.query.mark && pushedMark) {
		pushedMark = false;
		return router.back();
	}
	if (route.query.mark) {
		const query = { ...route.query };
		delete query.mark;
		delete query.from;
		router.replace({ query });
	}
}
const requestClose = () => confirmDiscard(finishClose);
function switchSession(row) {
	if (row.name === mark.state.row?.name) return;
	confirmDiscard(() => {
		mark.openSession(row, { tab: mark.state.tab });
		router.replace({ query: { ...route.query, mark: row.name } });
	});
}
// Back button (the ?mark= entry went away) closes the dialog
watch(
	() => route.query.mark,
	(name) => {
		if (name || !mark.state.open) return;
		if (!mark.dirty.value) return mark.close();
		// Unsaved changes: put the entry back and ask first
		router.push({ query: { ...route.query, mark: mark.state.row.name } });
		requestClose();
	},
);

async function save() {
	try {
		const r = await mark.save();
		if (!r) return;
		notify.success(`Attendance saved: ${r.present} present, ${r.absent} absent`);
		mark.close();
		finishClose();
		ap.page.reload();
		loadNotifications();
	} catch (err) {
		mark.state.saveError = "";
		notify.error(err, "Couldn't save attendance. Please try again.");
	}
}
function onRfid(seconds) {
	ap.patchSession(mark.state.row.name, { rfid_activated: true, rfid_seconds_left: seconds });
}

// ── Deep links once the sessions are in: ?mark=<session>, ?session=<session> ──
let linked = false;
watch(
	() => ap.page.data,
	async (d) => {
		if (!d || linked) return;
		linked = true;
		const find = (name) => d.sessions.find((s) => s.name === name);
		if (route.query.mark && find(String(route.query.mark))) {
			const tab = ap.tab.value === "cp" || ap.tab.value === "oh" ? "cp" : "att";
			mark.openSession(find(String(route.query.mark)), { tab });
		}
		const target = route.query.session && find(String(route.query.session));
		if (target) {
			const index = ap.filtered.value.findIndex((s) => s.name === target.name);
			if (index >= 0) ap.pageNo.value = Math.floor(index / ap.PAGE_SIZE) + 1;
			highlight.value = target.name;
			await nextTick();
			document.getElementById(`session-${CSS.escape(target.name)}`)?.scrollIntoView({ block: "center", behavior: "smooth" });
			setTimeout(() => (highlight.value = ""), 2500);
		}
	},
	{ immediate: true },
);

// Leaving the page (or the tab) with unsaved marks
function beforeUnload(e) {
	if (mark.state.open && mark.dirty.value) e.preventDefault();
}
window.addEventListener("beforeunload", beforeUnload);
onBeforeUnmount(() => window.removeEventListener("beforeunload", beforeUnload));
</script>
