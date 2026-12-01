<template>
	<!-- The signed-in faculty member: photo, name, designation · department, ID, HoD -->
	<section class="fp-card fp-fade flex items-center gap-4 border-l-4 !border-l-fp-accent p-4 sm:px-6 sm:py-5" aria-label="Faculty details">
		<span class="flex size-14 shrink-0 items-center justify-center overflow-hidden rounded-full bg-fp-accent text-xl-bold text-fp-on-accent sm:size-16">
			<img v-if="user.photo && !photoFailed" :src="user.photo" alt="" class="size-full object-cover" @error="photoFailed = true" />
			<span v-else aria-hidden="true">{{ user.initial }}</span>
		</span>
		<div class="min-w-0 flex-1">
			<p class="text-xs font-bold uppercase tracking-[0.08em] text-ink-gray-5">{{ greeting() }}</p>
			<h1 class="break-words text-xl-bold text-ink-gray-9 sm:text-2xl-bold">{{ user.full_name }}</h1>
			<p v-if="subline" class="mt-0.5 truncate text-sm text-ink-gray-6">{{ subline }}</p>
			<div class="mt-2 flex flex-wrap gap-1.5">
				<span v-if="faculty?.faculty_id" class="inline-flex items-center gap-1 rounded-full border border-fp-border bg-surface-gray-1 px-2 py-0.5 text-xs-semibold text-ink-gray-7">
					<span class="lucide-id-card size-3.5" aria-hidden="true" />{{ faculty.faculty_id }}
				</span>
				<span v-if="faculty?.is_hod" class="inline-flex items-center gap-1 rounded-full bg-fp-accent-soft px-2 py-0.5 text-xs-semibold text-fp-accent">
					<span class="lucide-award size-3.5" aria-hidden="true" />Head of Department
				</span>
			</div>
		</div>
		<RouterLink
			:to="{ name: 'profile' }"
			class="flex shrink-0 items-center gap-1.5 rounded-full border border-fp-border px-3 py-2 text-sm-medium text-fp-accent hover:bg-fp-accent-soft max-sm:size-10 max-sm:justify-center max-sm:p-0"
			aria-label="View profile"
		>
			<span class="max-sm:sr-only">View Profile</span>
			<span class="lucide-arrow-right size-4" aria-hidden="true" />
		</RouterLink>
	</section>
</template>

<script setup>
import { computed, ref } from "vue";
import { session } from "../../stores/session";
import { greeting } from "../../utils/format";

const user = computed(() => session.user);
const faculty = computed(() => session.faculty);
const subline = computed(() => [faculty.value?.designation, faculty.value?.department].filter(Boolean).join(" · "));
const photoFailed = ref(false);
</script>
