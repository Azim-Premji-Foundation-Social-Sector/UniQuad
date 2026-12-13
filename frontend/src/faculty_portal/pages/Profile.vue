<template>
	<div class="fp-stack">
		<PageHeader title="My Profile" description="Your professional information and assigned courses." />

		<LoadError v-if="res.error" what="your profile" :error="res.error" :loading="res.loading" @retry="res.reload()" />
		<PageSkeleton v-else-if="res.loading && !res.data" />

		<template v-else-if="f">
			<!-- Banner -->
			<section class="fp-card fp-fade flex flex-wrap items-center gap-x-5 gap-y-3 border-l-4 !border-l-fp-accent p-4 sm:px-6 sm:py-5">
				<div class="flex size-16 shrink-0 items-center justify-center overflow-hidden rounded-full bg-fp-accent-soft text-2xl-bold text-fp-accent sm:size-20">
					<img v-if="f.photo && !photoFailed" :src="f.photo" alt="" class="size-full object-cover" @error="photoFailed = true" />
					<span v-else aria-hidden="true">{{ (f.full_name || "F")[0] }}</span>
				</div>
				<div class="min-w-0 flex-1">
					<div class="flex flex-wrap items-center gap-2">
						<h2 class="break-words text-xl-bold text-ink-gray-9 sm:text-2xl-bold">{{ f.full_name }}</h2>
						<StatusBadge :status="f.status" :tone="f.status === 'Active' ? 'success' : 'neutral'" />
					</div>
					<p class="mt-1 text-sm text-ink-gray-6">
						<span class="font-mono">{{ f.faculty_id }}</span><template v-if="f.designation"> · {{ f.designation }}</template><template v-if="f.department"> · {{ f.department }}</template>
					</p>
				</div>
				<div v-if="session.settings.logo" class="hidden items-center gap-3 sm:flex">
					<img :src="session.settings.logo" alt="" class="h-12 w-auto object-contain" />
				</div>
			</section>

			<div class="grid items-start fp-gap lg:grid-cols-[minmax(0,1fr)_minmax(0,420px)]">
				<div class="fp-stack">
					<SectionCard v-for="card in cards" :key="card.title" :title="card.title" :icon="card.icon">
						<template #actions><Button size="sm" icon-left="lucide-pencil" label="Edit" :disabled="session.isPreview" @click="edit()" /></template>
						<dl class="grid gap-4 sm:grid-cols-2">
							<div v-for="r in card.rows" :key="r.label" class="flex min-w-0 items-start gap-3">
								<span class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-fp-accent-soft text-fp-accent"><span :class="[r.icon, 'size-4']" aria-hidden="true" /></span>
								<div class="min-w-0">
									<dt class="text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">{{ r.label }}</dt>
									<dd class="break-words text-sm-medium text-ink-gray-9">{{ r.value || "—" }}</dd>
								</div>
							</div>
						</dl>
						<div v-if="card.highlights" class="mt-4 rounded-4 bg-fp-info-soft p-3">
							<div class="mb-1 text-2xs font-semibold uppercase tracking-wide text-fp-info">Highlights</div>
							<p class="whitespace-pre-line text-p-sm text-ink-gray-8">{{ card.highlights }}</p>
						</div>
					</SectionCard>
				</div>

				<SectionCard title="Assigned courses" icon="lucide-book-open" flush>
					<template #actions><span class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs-semibold text-ink-gray-7">{{ classes.length }}</span></template>
					<EmptyState v-if="!classes.length" compact icon="lucide-book-x" title="No active courses" description="No courses are currently assigned to you." />
					<ul v-else class="divide-y divide-[var(--fp-border)]">
						<li v-for="c in classes" :key="c.name">
							<RouterLink :to="{ name: 'my-classes' }" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm-medium text-ink-gray-9">{{ c.label }}</div>
									<div class="truncate text-xs text-ink-gray-5">{{ [c.academic_term, c.academic_year].filter(Boolean).join(" | ") }}</div>
								</div>
								<span v-if="c.credits" class="shrink-0 rounded-full bg-fp-accent-soft px-2 py-0.5 text-xs-semibold text-fp-accent">{{ c.credits }} Cr</span>
								<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
							</RouterLink>
						</li>
					</ul>
				</SectionCard>
			</div>
		</template>

		<EditProfileDialog v-model:open="editing" :faculty="f" @saved="res.reload()" />
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import SectionCard from "../components/common/SectionCard.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import EditProfileDialog from "../components/profile/EditProfileDialog.vue";
import { useProfile } from "../composables/usePortalData";
import { session } from "../stores/session";

const res = useProfile();
const f = computed(() => res.data?.faculty);
const classes = computed(() => res.data?.classes || []);
const photoFailed = ref(false);
const editing = ref(false);
const edit = () => (editing.value = true);

const cards = computed(() => {
	const x = f.value || {};
	const years = x.experience_years || x.experience_years === 0 ? `${x.experience_years} year${x.experience_years === 1 ? "" : "s"}` : "";
	return [
		{
			title: "Personal information",
			icon: "lucide-user-round",
			rows: [
				{ label: "Faculty ID", icon: "lucide-id-card", value: x.faculty_id },
				{ label: "Designation", icon: "lucide-briefcase", value: x.designation },
				{ label: "Department", icon: "lucide-building-2", value: x.department },
				{ label: "Joining date", icon: "lucide-calendar", value: x.joining_date },
			],
		},
		{
			title: "Contact information",
			icon: "lucide-contact",
			rows: [
				{ label: "Email", icon: "lucide-mail", value: x.email },
				...(x.personal_email ? [{ label: "Personal email", icon: "lucide-mail", value: x.personal_email }] : []),
				{ label: "Phone", icon: "lucide-phone", value: x.phone },
			],
		},
		{
			title: "Academic information",
			icon: "lucide-graduation-cap",
			rows: [
				{ label: "Qualification", icon: "lucide-graduation-cap", value: x.qualification },
				{ label: "Specialization", icon: "lucide-flask-conical", value: x.specialization },
				{ label: "Experience", icon: "lucide-history", value: years },
				{ label: "Institution", icon: "lucide-landmark", value: x.institution },
			],
			highlights: x.highlights,
		},
	];
});
</script>
