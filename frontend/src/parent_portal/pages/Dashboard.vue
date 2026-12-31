<template>
	<div class="pp-stack">
		<PageSkeleton v-if="page.loading && !data" />
		<LoadError v-else-if="page.error && !data" what="the dashboard" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<WardBanner large :eyebrow="`${greeting()}, ${firstName(session.user.full_name)}`" :extra-facts="facts">
				<template v-if="data.hostel" #extra>
					<HostelStrip :hostel="data.hostel" />
				</template>
			</WardBanner>

			<div v-if="statusNotice" class="pp-card flex items-start gap-2.5 border-pp-warning px-4 py-3 text-sm text-pp-warning" role="status">
				<span class="lucide-info mt-0.5 size-4 shrink-0" aria-hidden="true" />
				<div>Enrolment status: <strong>{{ session.ward.status }}</strong> — please contact the Registrar's Office.</div>
			</div>

			<!-- Key figures -->
			<section class="pp-fade grid grid-cols-2 gap-2.5 sm:gap-3.5 lg:grid-cols-3 xl:grid-cols-5" aria-label="Key figures">
				<KpiTile
					label="Courses"
					icon="lucide-book-open"
					:value="data.course_count == null ? '—' : twoDigits(data.course_count)"
					:empty="data.course_count == null"
					:sub="data.course_count == null ? 'Not available' : data.course_count ? 'Current enrolment' : 'No courses enrolled yet'"
					:to="link('attendance')"
				/>
				<KpiTile v-if="session.menu.attendance" class="col-span-2 -order-1 xl:order-none xl:col-span-1" label="Attendance" icon="lucide-calendar-check" :to="link('attendance')" :sub="attSub">
					<div v-if="errors.attendance" class="text-3xl-bold text-ink-gray-4">—</div>
					<div v-else-if="data.attendance.courses.length" class="my-1 flex flex-col gap-1">
						<div v-for="c in data.attendance.courses.slice(0, 3)" :key="c.course_name" class="flex items-baseline justify-between gap-2 text-sm">
							<span class="min-w-0 truncate font-semibold text-ink-gray-9" :title="c.course_name">{{ c.course_name }}</span>
							<span class="shrink-0 font-bold tabular-nums" :class="c.pct != null && c.pct < threshold ? 'text-pp-danger' : 'text-pp-accent'">{{ percent(c.pct) }}</span>
						</div>
					</div>
					<div v-else class="text-3xl-bold text-ink-gray-4">—</div>
				</KpiTile>
				<KpiTile
					v-if="session.menu.results"
					label="Grades"
					icon="lucide-graduation-cap"
					:value="errors.results || !data.latest_result ? '—' : twoDigits(data.latest_grades.length)"
					:empty="!!errors.results || !data.latest_result"
					:sub="errors.results ? 'Unable to load' : data.latest_result ? `Subjects · ${data.latest_result.exam_name}` : 'No grades published yet'"
					:to="link('results')"
				/>
				<KpiTile
					v-if="session.menu.fees"
					label="Fees"
					icon="lucide-wallet"
					:value="feeValue"
					:empty="!!errors.fees || !data.fee_summary"
					:tone="data.fee_summary?.outstanding > 0 ? 'danger' : ''"
					:sub="feeSub"
					:to="link('fees')"
				/>
				<KpiTile
					label="Entry / exit"
					icon="lucide-contact-round"
					:value="errors.rfid || !data.rfid_logs.length ? '—' : data.rfid_logs[0].clock"
					:empty="!!errors.rfid || !data.rfid_logs.length"
					:sub="errors.rfid ? 'Unable to load' : data.rfid_logs.length ? `Last swipe · ${data.rfid_logs[0].date}` : 'No swipe records'"
					:button="!!data.rfid_logs.length"
					@click="data.rfid_logs.length && (swipesOpen = true)"
				/>
			</section>

			<div v-if="showAttendance || showFees" class="grid items-stretch pp-gap" :class="showAttendance && showFees ? 'lg:grid-cols-2' : ''">
				<AttendanceOverview v-if="showAttendance" :att="data.attendance" :failed="!!errors.attendance" :link="link('attendance')" @retry="page.reload()" />
				<FeeSummaryCard v-if="showFees" :fee="data.fee_summary" :failed="!!errors.fees" :link="link('fees')" @retry="page.reload()" />
			</div>

			<div class="grid items-stretch pp-gap lg:grid-cols-2">
				<SectionCard title="Time table" icon="lucide-calendar-days" flush>
					<template #actions><span class="text-xs font-medium text-ink-gray-5">Next 7 days</span></template>
					<LoadError v-if="errors.timetable" compact what="the time table" @retry="page.reload()" />
					<ScheduleList v-else :items="data.schedules" />
				</SectionCard>
				<SectionCard title="Entry / exit" icon="lucide-contact-round" flush>
					<template #actions>
						<span class="text-xs font-medium text-ink-gray-5">Latest 5</span>
						<button v-if="data.rfid_logs.length" type="button" class="rounded-3 text-sm font-semibold text-pp-accent hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pp-accent" aria-label="View all entry and exit swipes" aria-haspopup="dialog" @click="swipesOpen = true">View all</button>
					</template>
					<LoadError v-if="errors.rfid" compact what="entry and exit records" @retry="page.reload()" />
					<SwipeList v-else :items="data.rfid_logs" />
				</SectionCard>
			</div>

			<LatestGrades
				v-if="showGrades"
				:result="data.latest_result"
				:grades="data.latest_grades"
				:published-count="data.results_published_count"
				:failed="!!errors.results"
				:link="link('results')"
				@retry="page.reload()"
			/>
		</template>

		<SwipesDialog :open="swipesOpen" @close="swipesOpen = false" />
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import WardBanner from "../components/common/WardBanner.vue";
import KpiTile from "../components/common/KpiTile.vue";
import SectionCard from "../components/common/SectionCard.vue";
import HostelStrip from "../components/dashboard/HostelStrip.vue";
import AttendanceOverview from "../components/dashboard/AttendanceOverview.vue";
import FeeSummaryCard from "../components/dashboard/FeeSummaryCard.vue";
import ScheduleList from "../components/dashboard/ScheduleList.vue";
import SwipeList from "../components/dashboard/SwipeList.vue";
import SwipesDialog from "../components/dashboard/SwipesDialog.vue";
import LatestGrades from "../components/dashboard/LatestGrades.vue";
import { parentPortalApi } from "../services/parentPortal";
import { session } from "../stores/session";
import { firstName, greeting, percent, twoDigits } from "../utils/format";

const page = parentPortalApi.dashboard(() => session.activeWard);
const data = computed(() => page.data);
const errors = computed(() => data.value?.load_errors || {});
const settings = computed(() => session.settings);
const threshold = computed(() => Number(settings.value.att_good_threshold) || 75);

/** A section's route, only when that section is switched on (Menu Visibility). */
function link(section) {
	return session.menu[section] ? { name: section, query: { ward: session.activeWard } } : null;
}

// Full entry / exit history: a dialog over the dashboard (so it follows the dashboard's menu switch)
const swipesOpen = ref(false);

// Dashboard Features switches; a card for a switched-off section stays hidden too
const showAttendance = computed(() => !!settings.value.show_attendance_overview && session.menu.attendance);
const showFees = computed(() => !!settings.value.show_fee_summary && session.menu.fees);
const showGrades = computed(() => !!settings.value.show_latest_result && session.menu.results);

const facts = computed(() => [
	{ label: "Enrolment no.", value: data.value?.enrolment_no },
	{ label: "Courses", value: data.value?.course_count == null ? "—" : twoDigits(data.value.course_count) },
]);

const statusNotice = computed(() => {
	const s = session.ward?.status;
	return s && !["Active", "Graduated", "Alumni"].includes(s);
});

const attSub = computed(() => {
	if (errors.value.attendance) return "Unable to load";
	const n = data.value.attendance.courses.length;
	if (!n) return "No attendance data yet";
	return `${n > 3 ? `+${n - 3} more · ` : ""}Course-wise attendance`;
});

const feeValue = computed(() => {
	const f = data.value.fee_summary;
	if (errors.value.fees || !f) return "—";
	return f.outstanding > 0 ? f.fmt_outstanding : f.fmt_paid;
});
const feeSub = computed(() => {
	const f = data.value.fee_summary;
	if (errors.value.fees) return "Unable to load";
	if (!f) return "No payment information";
	return f.outstanding > 0 ? "Outstanding" : "Paid · no dues";
});
</script>
