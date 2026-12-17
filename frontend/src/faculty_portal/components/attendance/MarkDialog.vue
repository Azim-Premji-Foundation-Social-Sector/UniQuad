<template>
	<!-- Student Attendance Tool: mark one session (and its Class / OH participation). -->
	<Dialog :open="m.state.open" size="5xl" bare @update:open="(v) => !v && $emit('request-close')">
		<div class="flex max-h-[92vh] flex-col bg-surface-elevation-1 text-ink-gray-8 sm:max-h-[88vh]">
			<header class="flex shrink-0 items-start gap-3 border-b border-fp-border px-4 py-3.5 sm:px-6">
				<span class="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-4 bg-fp-accent-soft text-fp-accent">
					<span class="lucide-user-check size-5" aria-hidden="true" />
				</span>
				<div class="min-w-0 flex-1">
					<p class="text-xs font-semibold uppercase tracking-wide text-ink-gray-5">Student Attendance Tool</p>
					<h2 class="truncate text-lg-semibold text-ink-gray-9">{{ row?.course_name }}</h2>
					<p class="mt-0.5 flex flex-wrap gap-x-3 text-xs text-ink-gray-6">
						<span class="flex items-center gap-1"><span class="lucide-calendar size-3.5" aria-hidden="true" />{{ row?.session_date_fmt }}</span>
						<span class="flex items-center gap-1"><span class="lucide-clock size-3.5" aria-hidden="true" />{{ row?.from_time }} – {{ row?.to_time }}</span>
						<span class="flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ row?.venue }}</span>
					</p>
				</div>
				<button type="button" class="rounded-4 p-1.5 text-ink-gray-5 hover:bg-surface-gray-2" aria-label="Close" @click="$emit('request-close')">
					<span class="lucide-x size-5" aria-hidden="true" />
				</button>
			</header>

			<!-- Other sessions of this class on the same day -->
			<!-- shrink-0: in the height-capped column, overflow-x-auto let flex squash this strip and clip the chips -->
			<nav v-if="siblings.length > 1" class="flex shrink-0 items-center gap-2 overflow-x-auto overflow-y-hidden border-b border-fp-border bg-surface-gray-1 px-4 py-3 sm:px-6" aria-label="Sessions this day">
				<button
					v-for="s in siblings"
					:key="s.name"
					type="button"
					class="flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3.5 py-1.5 text-xs-semibold leading-none"
					:class="s.name === row?.name ? 'border-fp-accent bg-fp-accent text-fp-on-accent' : 'border-fp-border bg-surface-elevation-1 text-ink-gray-7 hover:bg-surface-gray-2'"
					:aria-current="s.name === row?.name ? 'true' : undefined"
					@click="$emit('switch', s)"
				>
					<span v-if="s.locked" class="lucide-lock size-3" aria-hidden="true" />{{ s.from_time }} · {{ s.marked ? "Marked" : s.computed_status }}
				</button>
			</nav>

			<div class="flex-1 overflow-y-auto px-4 py-4 sm:px-6">
				<div v-if="row && notes.length" class="mb-3 space-y-2">
					<p v-for="n in notes" :key="n.text" class="fp-radius-sm flex items-start gap-2 px-3 py-2 text-sm" :class="n.cls">
						<span :class="[n.icon, 'mt-0.5 size-4 shrink-0']" aria-hidden="true" /><span>{{ n.text }}</span>
					</p>
				</div>

				<div class="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
					<div class="flex gap-3 text-sm" aria-live="polite">
						<span>Total: <b class="text-ink-gray-9">{{ m.counts.value.total }}</b></span>
						<span class="text-fp-success">Present: <b>{{ m.counts.value.present }}</b></span>
						<span class="text-fp-danger">Absent: <b>{{ m.counts.value.absent }}</b></span>
					</div>
					<div class="flex w-full flex-wrap items-center gap-2 sm:w-auto sm:flex-1 sm:justify-end">
						<TabButtons v-if="showTabs" v-model="m.state.tab" :options="tabOptions" />
						<TextInput v-model="m.state.search" class="min-w-0 flex-1 basis-full sm:flex-none sm:basis-auto sm:w-48" size="sm" placeholder="Search students…" aria-label="Search students">
							<template #prefix><span class="lucide-search size-3.5" aria-hidden="true" /></template>
						</TextInput>
						<template v-if="bulk">
							<Button size="sm" label="Check all" @click="m.setAll(true)" />
							<Button size="sm" label="Uncheck all" @click="m.setAll(false)" />
						</template>
						<RfidControl v-if="row && !m.readOnly.value" :session="row" @activated="(s) => $emit('rfid', s)" />
					</div>
				</div>

				<div v-if="m.state.loading" class="space-y-2"><Skeleton v-for="i in 6" :key="i" class="h-12 w-full rounded-4" /></div>
				<LoadError v-else-if="m.state.error" compact what="the students" :error="m.state.error" @retry="m.openSession(row)" />
				<template v-else-if="m.state.tab === 'cp'">
					<div v-if="m.state.cp.loading" class="space-y-2"><Skeleton v-for="i in 6" :key="i" class="h-12 w-full rounded-4" /></div>
					<LoadError v-else-if="m.state.cp.error" compact what="the participants" :error="m.state.cp.error" @retry="m.loadParticipation()" />
					<ParticipationList
						v-else
						:ctx="m.state.cp.ctx"
						:students="filter(m.state.cp.students)"
						:roster-status="m.rosterStatus"
						:grade-error="m.gradeError"
						:read-only="m.readOnly.value"
					/>
				</template>
				<template v-else>
					<EmptyState v-if="!m.state.roster.length" compact icon="lucide-users" title="No students on this session's roster" />
					<RosterList v-else :students="filter(m.state.roster)" :read-only="m.readOnly.value" @history="(s) => (history = s)" />
				</template>
				<ErrorMessage v-if="m.state.saveError" class="mt-3" :message="m.state.saveError" />
			</div>

			<footer class="flex flex-wrap items-center gap-3 border-t border-fp-border px-4 py-3 sm:px-6">
				<div class="min-w-0 flex-1 space-y-0.5 text-xs text-ink-gray-5">
					<p v-if="audit" class="flex items-center gap-1.5"><span class="lucide-file-clock size-3.5" aria-hidden="true" />Last updated by {{ audit.last_updated_by }} · {{ audit.last_updated_on }}</p>
					<p v-if="audit?.rfid_activated_on" class="flex items-center gap-1.5"><span class="lucide-radio-tower size-3.5" aria-hidden="true" />Biometric activated on {{ audit.rfid_activated_on }} by {{ audit.rfid_activated_by }}</p>
					<p v-else-if="audit" class="flex items-center gap-1.5"><span class="lucide-wifi-off size-3.5" aria-hidden="true" />Biometric attendance not activated</p>
				</div>
				<Button label="Cancel" @click="$emit('request-close')" />
				<Button
					v-if="!m.readOnly.value"
					variant="solid"
					class="fp-btn-brand"
					icon-left="lucide-save"
					label="Save Attendance"
					:loading="m.state.saving"
					:disabled="m.state.loading || !!m.state.error || !m.state.roster.length"
					@click="$emit('save')"
				/>
			</footer>
		</div>
		<HistoryDialog :student="history" @close="history = null" />
	</Dialog>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, Dialog, ErrorMessage, Skeleton, TabButtons, TextInput } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import RfidControl from "./RfidControl.vue";
import RosterList from "./RosterList.vue";
import ParticipationList from "./ParticipationList.vue";
import HistoryDialog from "./HistoryDialog.vue";
import { session } from "../../stores/session";

const props = defineProps({
	// useAttendanceMark() instance
	m: { type: Object, required: true },
	// sessions of the same class, kind and day (the strip)
	siblings: { type: Array, default: () => [] },
});
defineEmits(["request-close", "save", "switch", "rfid"]);

const history = ref(null);
const row = computed(() => props.m.state.row);
const audit = computed(() => props.m.state.audit);
const lock = computed(() => props.m.state.lock || {});

const showTabs = computed(() => !!row.value && (row.value.category !== "oh" ? row.value.has_cp || props.m.state.cp.loaded : props.m.cpAvailable.value));
const tabOptions = computed(() => {
	const cpLabel = props.m.state.cp.ctx?.tab_label || (row.value?.category === "oh" ? "Office Hours Participants" : "Class Participants");
	return row.value?.category === "oh"
		? [{ value: "cp", label: cpLabel, icon: "lucide-users" }, { value: "att", label: "Attendance", icon: "lucide-user-check" }]
		: [{ value: "att", label: "Attendance", icon: "lucide-user-check" }, { value: "cp", label: cpLabel, icon: "lucide-users" }];
});
const bulk = computed(() => !!session.settings.enable_bulk_attendance && !props.m.readOnly.value);

const notes = computed(() => {
	const out = [];
	const reason = props.m.readOnlyReason.value;
	if (reason === "locked") out.push({ icon: "lucide-lock", cls: "bg-surface-gray-2 text-ink-gray-7", text: `Attendance locked on ${lock.value.lock_at || row.value.lock_at_fmt}. Contact AAD to reopen it.` });
	if (reason === "not_held") out.push({ icon: "lucide-calendar-x", cls: "bg-surface-gray-2 text-ink-gray-7", text: `This session was ${String(row.value.status || "cancelled").toLowerCase()}: attendance can't be recorded.` });
	if (reason === "upcoming") out.push({ icon: "lucide-clock-alert", cls: "bg-fp-info-soft text-ink-gray-8", text: "Upcoming session — attendance and marks can be recorded once it has started." });
	if (reason === "disabled") out.push({ icon: "lucide-ban", cls: "bg-surface-gray-2 text-ink-gray-7", text: "Attendance marking is turned off in the Faculty Portal. You can view attendance only." });
	if (reason === "preview") out.push({ icon: "lucide-eye", cls: "bg-fp-info-soft text-ink-gray-8", text: "Admin preview: saving is turned off." });
	if (lock.value.reopened && !lock.value.locked) {
		out.push({
			icon: "lucide-lock-open",
			cls: "bg-fp-info-soft text-ink-gray-8",
			text: `Reopened by ${lock.value.reopened_by || "AAD"} on ${lock.value.reopened_on || ""}${lock.value.reopen_reason ? ` — ${lock.value.reopen_reason}` : ""}${lock.value.notice ? `. ${lock.value.notice}` : ""}`,
		});
	}
	return out;
});

function filter(list) {
	const q = props.m.state.search.trim().toLowerCase();
	if (!q) return list;
	return list.filter((s) => `${s.student_name} ${s.reg_id} ${s.student}`.toLowerCase().includes(q));
}
</script>
