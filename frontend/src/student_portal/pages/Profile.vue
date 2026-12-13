<template>
	<div class="space-y-4">
		<LoadError v-if="res.error && !data" what="your profile" :error="res.error" :loading="res.loading" hint="Please try again later or contact the Registrar's Office if this continues." @retry="res.reload()" />
		<PageSkeleton v-else-if="!data" :blocks="['hero-lg', 'grid2', 'grid2']" what="your profile" />

		<template v-else>
			<!-- Hero -->
			<section class="sp-card sp-fade flex flex-wrap items-center gap-4 px-4 py-5 sm:px-6">
				<div class="flex size-24 shrink-0 items-center justify-center overflow-hidden rounded-full border-4 border-sp-card bg-sp-accent-soft text-sp-accent shadow">
					<img v-if="p.photo && !photoFailed" :src="p.photo" :alt="p.full_name" class="size-full object-cover" @error="photoFailed = true" />
					<span v-else class="lucide-user size-12" aria-hidden="true" />
				</div>
				<div class="min-w-0 flex-1 space-y-2">
					<div class="flex flex-wrap gap-x-8 gap-y-2">
						<div class="min-w-0">
							<p class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">Student Name</p>
							<h1 class="break-words text-xl-bold text-ink-gray-9">{{ p.full_name }}</h1>
						</div>
						<div>
							<p class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">Student ID</p>
							<p class="text-xl-bold text-ink-gray-9">{{ p.student_id }}</p>
						</div>
					</div>
					<div class="flex flex-wrap gap-1.5">
						<span v-if="p.programme" class="max-w-full break-words rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs font-semibold text-ink-gray-7">Programme: {{ p.programme }}</span>
						<StatusBadge v-if="p.student_status" :status="p.student_status" :icon="false" />
					</div>
				</div>
			</section>

			<div class="grid items-start gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
				<div class="min-w-0 space-y-4">
					<SectionCard title="Personal Information" icon="lucide-user">
						<InfoList :fields="personal" />
					</SectionCard>
					<SectionCard title="Contact Information" icon="lucide-contact">
						<InfoList :fields="contact" />
					</SectionCard>
					<SectionCard title="Academic Information" icon="lucide-graduation-cap">
						<InfoList :fields="academic" />
					</SectionCard>
					<BankDetailsCard :bank="data.bank" @changed="res.reload()" />
					<GuardiansCard :guardians="data.guardians" :relations="data.relations" @changed="res.reload()" />
				</div>

				<div class="min-w-0 space-y-4">
					<SectionCard title="Hostel" icon="lucide-bed-double">
						<template v-if="p.is_hosteller">
							<p class="mb-3 flex items-center gap-2 text-sm-semibold text-sp-success"><span class="lucide-building-2 size-4" aria-hidden="true" />Resident · Hostel accommodation allotted</p>
							<InfoList :fields="hostel" />
						</template>
						<EmptyState v-else compact icon="lucide-house" title="Day scholar" description="No hostel accommodation is allotted to you." />
					</SectionCard>

					<SectionCard title="Prior Qualifications" icon="lucide-school">
						<ul v-if="data.ug_degrees.length" class="divide-y divide-[var(--sp-border)]">
							<li v-for="(ug, i) in data.ug_degrees" :key="i" class="py-2.5 first:pt-0 last:pb-0">
								<p class="break-words text-sm-semibold text-ink-gray-9">{{ ug.degree || "—" }}</p>
								<p class="break-words text-sm text-ink-gray-7">{{ ug.institution || "—" }}</p>
								<p class="text-xs text-ink-gray-5">{{ ug.year_of_passing || "—" }} <span aria-hidden="true">|</span> {{ ug.percentage || "—" }}</p>
							</li>
						</ul>
						<EmptyState v-else compact icon="lucide-school" title="No prior qualifications listed." />
					</SectionCard>

					<SectionCard v-if="actions.length" title="Quick Actions" icon="lucide-zap">
						<div class="space-y-2">
							<RouterLink
								v-for="a in actions"
								:key="a.route"
								:to="{ name: a.route }"
								class="flex min-h-14 items-center gap-3 rounded-5 border border-sp-border px-3 py-2.5 hover:border-sp-accent-mid active:bg-surface-gray-1"
							>
								<span class="flex size-9 shrink-0 items-center justify-center rounded-4 bg-sp-accent-soft text-sp-accent"><span :class="[a.icon, 'size-[18px]']" aria-hidden="true" /></span>
								<span class="min-w-0 flex-1">
									<span class="block text-sm-semibold text-ink-gray-9">{{ a.label }}</span>
									<span class="block text-xs text-ink-gray-5">{{ a.sub }}</span>
								</span>
								<span class="lucide-chevron-right size-4 text-ink-gray-4" aria-hidden="true" />
							</RouterLink>
						</div>
					</SectionCard>
				</div>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { session } from "../stores/session";
import { useProfile } from "../composables/useHome";
import LoadError from "../components/common/LoadError.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import SectionCard from "../components/common/SectionCard.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import EmptyState from "../components/common/EmptyState.vue";
import InfoList from "../components/profile/InfoList.vue";
import BankDetailsCard from "../components/profile/BankDetailsCard.vue";
import GuardiansCard from "../components/profile/GuardiansCard.vue";

const res = useProfile();
const data = computed(() => res.data);
const p = computed(() => data.value?.profile || {});
const photoFailed = ref(false);

const personal = computed(() => [
	{ label: "Full Name", value: p.value.full_name },
	{ label: "Date of Birth", value: p.value.dob },
	{ label: "Gender", value: p.value.gender },
	{ label: "Nationality", value: p.value.nationality },
	{ label: "Category / Quota", value: p.value.quota },
]);
const contact = computed(() => [
	{ label: "Login Email", value: p.value.login_email },
	{ label: "Official Email", value: p.value.official_email },
	{ label: "Personal Email", value: p.value.personal_email },
	{ label: "Phone", value: p.value.phone },
	{ label: "Present Address", value: p.value.present_address, wide: true },
	...(p.value.permanent_address && p.value.permanent_address !== p.value.present_address
		? [{ label: "Permanent Address", value: p.value.permanent_address, wide: true }]
		: []),
]);
const academic = computed(() => [
	{ label: "Student ID", value: p.value.registration_id },
	{ label: "Programme", value: p.value.programme },
	{ label: "Department", value: p.value.department },
	{ label: "Batch", value: p.value.batch },
	{ label: "Current Term", value: p.value.current_term },
	{ label: "Academic Year", value: p.value.academic_year },
	{ label: "Admission Type", value: p.value.admission_type },
]);
const hostel = computed(() => [
	{ label: "Hostel", value: p.value.hostel },
	{ label: "Room Number", value: p.value.hostel_room },
	{ label: "Bed", value: p.value.hostel_bed },
	{ label: "Mess Type", value: p.value.meal_plan },
]);

// Same four as before, each only when its page is switched on ("Raise a Ticket" now opens the
// Helpdesk page; the old link went to /student-portal/helpdesk, a 404)
const ACTIONS = [
	{ key: "fees", route: "fees", label: "Fees & Payments", sub: "View fee details", icon: "lucide-receipt" },
	{ key: "hostel", route: "hostel", label: "Hostel Details", sub: "View hostel information", icon: "lucide-bed-double" },
	{ key: "support", route: "support", label: "Raise a Ticket", sub: "Get support from helpdesk", icon: "lucide-headset" },
	{ key: "timetable", route: "timetable", label: "View Timetable", sub: "Check your class schedule", icon: "lucide-calendar-days" },
];
const actions = computed(() => ACTIONS.filter((a) => session.menu?.[a.key]));
</script>
