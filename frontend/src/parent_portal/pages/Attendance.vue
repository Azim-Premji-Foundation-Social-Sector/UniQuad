<template>
	<div class="pp-stack">
		<PageTitle title="Attendance" />
		<PageSkeleton v-if="page.loading && !data" />
		<LoadError v-else-if="page.error && !data" what="attendance" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<WardBanner eyebrow="Attendance report" />

			<div v-if="data.below > 0" class="pp-card flex items-start gap-2.5 border-pp-danger px-4 py-3 text-sm font-semibold text-pp-danger" role="alert">
				<span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true" />
				{{ plural(data.below, "course") }} below {{ threshold }}% attendance
			</div>

			<section v-if="data.courses.length" class="grid grid-cols-2 gap-2.5 sm:gap-3.5 lg:grid-cols-4" aria-label="Attendance summary">
				<KpiTile label="Average" icon="lucide-chart-column" :value="percent(data.avg)" :empty="data.avg == null" sub="Across all courses" />
				<KpiTile label="Courses" icon="lucide-book-open" :value="twoDigits(data.total)" sub="With attendance records" />
				<KpiTile label="Below threshold" icon="lucide-triangle-alert" :value="twoDigits(data.below)" :tone="data.below ? 'danger' : ''" :sub="`Under ${threshold}%`" />
				<KpiTile label="Exam eligible" icon="lucide-shield-check" :value="twoDigits(data.eligible)" :sub="`of ${data.total} courses`" />
			</section>

			<template v-if="data.courses.length">
				<SectionCard title="Course-wise attendance" icon="lucide-chart-column">
					<CourseBars :courses="data.courses" :labels="data.labels" />
				</SectionCard>
				<SectionCard title="Courses" icon="lucide-book-open" flush>
					<CourseTable :courses="data.courses" />
				</SectionCard>
			</template>
			<div v-else class="pp-card">
				<EmptyState icon="lucide-calendar-x" title="No attendance records yet" description="Attendance will appear once sessions are recorded by faculty." />
			</div>

			<AttendanceCalendar :initial="data.calendar" @open-day="openDay" />
		</template>

		<DayDialog :open="!!day.date" :date="day.date" :day="day.data" @close="day.date = ''" />
	</div>
</template>

<script setup>
import { computed, reactive } from "vue";
import PageTitle from "../components/common/PageTitle.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import WardBanner from "../components/common/WardBanner.vue";
import KpiTile from "../components/common/KpiTile.vue";
import SectionCard from "../components/common/SectionCard.vue";
import EmptyState from "../components/common/EmptyState.vue";
import CourseBars from "../components/attendance/CourseBars.vue";
import CourseTable from "../components/attendance/CourseTable.vue";
import AttendanceCalendar from "../components/attendance/AttendanceCalendar.vue";
import DayDialog from "../components/attendance/DayDialog.vue";
import { parentPortalApi } from "../services/parentPortal";
import { session } from "../stores/session";
import { percent, plural, twoDigits } from "../utils/format";

const page = parentPortalApi.attendance(() => session.activeWard);
const data = computed(() => page.data);
const threshold = computed(() => Math.round(Number(session.settings.att_good_threshold) || 75));

const day = reactive({ date: "", data: null });
function openDay(date, info) {
	day.date = date;
	day.data = info;
}
</script>
