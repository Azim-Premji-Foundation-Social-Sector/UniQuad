<template>
	<div class="space-y-4">
		<StudentHero :student="session.student || {}" :info="data?.student || {}" />

		<LoadError v-if="res.error && !data" what="the dashboard" :error="res.error" :loading="res.loading" @retry="res.reload()" />
		<PageSkeleton v-else-if="!data" :blocks="['hero', 'kpi-4', 'grid2', 'grid2']" what="your dashboard" />

		<template v-else>
			<AnnouncementTicker v-if="panels.show_announcements_ticker" :items="data.ticker || []" :to="menu.announcements ? { name: 'announcements' } : null" />

			<!-- Key figures -->
			<div class="grid grid-cols-1 gap-3 min-[360px]:grid-cols-2" :class="kpis.length > 2 ? 'lg:grid-cols-4' : ''">
				<KpiTile v-for="k in kpis" :key="k.label" v-bind="k" />
			</div>

			<!-- Shortcuts + today's classes beside the calendar. On wide screens the row is as tall as
			     the left column (at least 38rem); the calendar fills that height and Today's Classes
			     stretches to it, so neither side leaves a gap. -->
			<div class="grid gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
				<div v-if="hasLeft" class="flex min-w-0 flex-col gap-4 xl:min-h-[38rem]">
					<QuickActions v-if="settings.show_quick_actions" :menu="menu" />
					<ClassesPanel v-if="panels.show_today_classes" class="flex-1" :today="data.todays_classes || []" :timetable-on="!!menu.timetable" />
				</div>
				<!-- My Calendar: shared with the Timetable page -->
				<div class="min-w-0" :class="hasLeft ? 'xl:relative' : 'xl:col-span-2'">
					<StudentCalendar :class="hasLeft ? 'xl:absolute xl:inset-0' : ''" prefs-key="spd-cal-prefs-fill" default-view="day" :fill="hasLeft" />
				</div>
			</div>

			<!-- Hidden with no current courses: the Current Courses tile already says so -->
			<CourseInsights v-if="panels.show_course_insights && data.courses?.length" :items="data.courses || []" :settings="settings" :courses-on="!!menu.courses" />

			<div v-if="panels.show_enrollment_info || panels.show_fee_summary" class="grid gap-4 lg:grid-cols-2">
				<EnrollmentInfo v-if="panels.show_enrollment_info" :enrollment="data.enrollment" :enrollment-on="!!menu.enrollment" />
				<FeeSummary
					v-if="panels.show_fee_summary"
					:outstanding="data.kpis.total_outstanding"
					:count="data.kpis.outstanding_count"
					:invoices="data.fee_invoices || []"
					:fees-on="!!menu.fees"
				/>
			</div>

			<ImportantLinks :settings="settings" />
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { session } from "../stores/session";
import { useDashboard } from "../composables/useHome";
import { inr } from "../utils/home";
import { percent } from "../utils/format";
import { attendanceBand } from "../utils/attendance";
import LoadError from "../components/common/LoadError.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import KpiTile from "../components/common/KpiTile.vue";
import StudentHero from "../components/dashboard/StudentHero.vue";
import AnnouncementTicker from "../components/dashboard/AnnouncementTicker.vue";
import QuickActions from "../components/dashboard/QuickActions.vue";
import ClassesPanel from "../components/dashboard/ClassesPanel.vue";
import CourseInsights from "../components/dashboard/CourseInsights.vue";
import EnrollmentInfo from "../components/dashboard/EnrollmentInfo.vue";
import FeeSummary from "../components/dashboard/FeeSummary.vue";
import ImportantLinks from "../components/dashboard/ImportantLinks.vue";
import StudentCalendar from "../components/calendar/StudentCalendar.vue";

const res = useDashboard();
const data = computed(() => res.data);
const settings = computed(() => session.settings || {});
const menu = computed(() => session.menu || {});
const panels = computed(() => data.value?.panels || {});
// Quick Actions / Today's Classes column beside the calendar
const hasLeft = computed(() => !!(settings.value.show_quick_actions || panels.value.show_today_classes));

// A tile links to its page only when that page is switched on
const link = (key, route) => (menu.value[key] ? { name: route } : null);

const kpis = computed(() => {
	const k = data.value?.kpis || {};
	const out = [
		{
			label: "Current Courses",
			icon: "lucide-book-open",
			value: String(k.course_count ?? 0),
			sub: k.course_count ? "Enrolled this academic year" : "No current courses",
			to: link("courses", "courses"),
			empty: !k.course_count,
		},
	];
	if (panels.value.show_fee_summary) {
		out.push({
			label: "Fee Outstanding",
			icon: "lucide-wallet",
			value: inr(k.has_dues ? k.total_outstanding : 0),
			sub: k.has_dues ? "Payment due" : "All fees cleared",
			to: link("fees", "fees"),
			tone: k.has_dues ? "danger" : "",
		});
	}
	if (panels.value.show_cgpa) {
		out.push({ label: "CGPA", icon: "lucide-award", value: k.cgpa ? Number(k.cgpa).toFixed(2) : "—", sub: "Cumulative grade point average", to: link("results", "results"), empty: !k.cgpa });
	}
	if (panels.value.show_course_insights) {
		const band = k.course_count || k.avg_attendance ? attendanceBand(k.avg_attendance, settings.value) : null;
		out.push({
			label: "Attendance",
			icon: "lucide-user-check",
			value: k.avg_attendance ? percent(k.avg_attendance) : "—",
			sub: band ? `${band.label} · eligible in ${k.courses_eligible} course${k.courses_eligible === 1 ? "" : "s"}` : "No attendance yet",
			to: link("attendance", "attendance"),
			empty: !k.avg_attendance,
		});
	}
	return out;
});
</script>
