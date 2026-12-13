<template>
	<!-- Dashboard. Panels follow Faculty Portal Settings > Dashboard Features (and the faculty
	     member's own "hide" preferences, merged into the same flags on the server). -->
	<div class="fp-stack">
		<FacultyCard />
		<AnnouncementTicker v-if="settings.show_announcements_ticker && ticker.data?.length" :items="ticker.data" />

		<div v-if="dash.loading && !dash.data" class="fp-stack" aria-busy="true">
			<div class="grid fp-gap lg:grid-cols-2"><Skeleton class="h-56 rounded-6" /><Skeleton class="h-56 rounded-6" /></div>
			<div class="grid grid-cols-1 fp-gap min-[420px]:grid-cols-2 lg:grid-cols-3"><Skeleton v-for="i in 3" :key="i" class="h-28 rounded-6" /></div>
		</div>
		<LoadError v-else-if="dash.error && !dash.data" what="the dashboard" :error="dash.error" :loading="dash.loading" @retry="dash.reload()" />
		<template v-else-if="d">
			<SessionLists v-if="settings.show_today_schedule" :today="d.todays_sessions" :upcoming="d.upcoming_sessions" :today-label="d.today_label" />
			<StatTiles v-if="settings.show_class_statistics" :kpis="d.kpis" @drill="drill.show" />
			<PendingTasks v-if="settings.show_pending_evaluations && session.menu.attendance" :counts="d.task_counts" />
		</template>

		<div ref="calendarEl">
			<FacultyCalendar ref="calendar" @sync="syncOpen = true" />
		</div>
		<QuickActions v-if="settings.show_quick_actions" />

		<DrillDialog :d="drill" />
		<CalendarSyncDialog v-model:open="syncOpen" :emails="d?.sync_emails || {}" />
	</div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from "vue";
import { Skeleton } from "frappe-ui";
import FacultyCard from "../components/dashboard/FacultyCard.vue";
import AnnouncementTicker from "../components/dashboard/AnnouncementTicker.vue";
import SessionLists from "../components/dashboard/SessionLists.vue";
import StatTiles from "../components/dashboard/StatTiles.vue";
import PendingTasks from "../components/dashboard/PendingTasks.vue";
import QuickActions from "../components/dashboard/QuickActions.vue";
import DrillDialog from "../components/dashboard/DrillDialog.vue";
import CalendarSyncDialog from "../components/dashboard/CalendarSyncDialog.vue";
import FacultyCalendar from "../components/calendar/FacultyCalendar.vue";
import LoadError from "../components/common/LoadError.vue";
import { dashboardApi } from "../services/dashboard";
import { useDrilldown } from "../composables/useDrilldown";
import { session } from "../stores/session";

const settings = computed(() => session.settings);
const dash = dashboardApi.dashboard();
const ticker = dashboardApi.ticker(!!session.settings.show_announcements_ticker);
const d = computed(() => dash.data);
const drill = useDrilldown();
const syncOpen = ref(false);

// Back from a session opened on the calendar: bring the calendar into view again
const calendar = ref(null);
const calendarEl = ref(null);
onMounted(async () => {
	if (calendar.value?.cal?.hadReturn) {
		await nextTick();
		calendarEl.value?.scrollIntoView({ block: "start" });
	}
});
</script>
