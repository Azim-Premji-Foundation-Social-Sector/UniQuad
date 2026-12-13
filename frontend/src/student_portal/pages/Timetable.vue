<template>
	<div class="space-y-4">
		<PageHeader title="Timetable" description="Your classes, office hours and university events.">
			<template #actions>
				<Button icon-left="lucide-refresh-cw" label="Sync to My Calendar" :disabled="!data" @click="syncOpen = true" />
			</template>
		</PageHeader>

		<LoadError v-if="res.error && !data" what="your timetable" :error="res.error" :loading="res.loading" @retry="res.reload()" />
		<template v-else-if="data">
			<!-- Course filter (?course= deep links keep working) -->
			<div class="sp-card flex flex-wrap items-end gap-3 p-3">
				<FormControl
					v-model="course"
					type="select"
					label="Course"
					class="w-full sm:w-80"
					:options="courseOptions"
					:disabled="!data.courses.length"
				/>
				<p v-if="!data.courses.length" class="pb-2 text-p-sm text-ink-gray-5">You are not enrolled in any classes yet; university events still show below.</p>
			</div>

			<StudentCalendar
				title="Schedule"
				prefs-key="spd-cal-prefs-page"
				default-view="week"
				:initial-view="queryString('view')"
				:initial-date="queryString('from_date')"
				:course="course"
				tall
			/>
			<SyncCalendarDialog v-model:open="syncOpen" :emails="data.sync_emails" />
		</template>
		<PageSkeleton v-else :blocks="['toolbar', 'calendar']" what="your timetable" />
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, FormControl } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import LoadError from "../components/common/LoadError.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import StudentCalendar from "../components/calendar/StudentCalendar.vue";
import SyncCalendarDialog from "../components/timetable/SyncCalendarDialog.vue";
import { useTimetable } from "../composables/useHome";

const route = useRoute();
const router = useRouter();
const res = useTimetable();
const data = computed(() => res.data);
const syncOpen = ref(false);

const queryString = (key) => (typeof route.query[key] === "string" ? route.query[key] : "");

const courseOptions = computed(() => [
	{ label: "All Courses", value: "" },
	...(data.value?.courses || []).map((c) => ({ label: c.name, value: c.id })),
]);

// ?course=<Classes name>: only one of the student's own classes; anything else means all
const course = computed({
	get() {
		const q = queryString("course");
		return (data.value?.courses || []).some((c) => c.id === q) ? q : "";
	},
	set(value) {
		const query = { ...route.query };
		if (value) query.course = value;
		else delete query.course;
		router.replace({ query });
	},
});
</script>
