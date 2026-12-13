<template>
	<!-- The selected student: photo, name, status, programme, batch, and facts. The dashboard adds
	     a greeting and the hostel strip (#extra). -->
	<section
		class="pp-ward-banner pp-card pp-fade flex flex-wrap items-center gap-x-5 gap-y-3 border-l-4 !border-l-pp-accent p-4 sm:px-6 sm:py-5"
		aria-label="Selected student"
	>
		<div class="flex min-w-0 flex-[1_1_320px] items-center gap-4">
			<div
				class="flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-pp-accent-soft font-bold text-pp-accent"
				:class="large ? 'size-16 text-2xl sm:size-24 sm:text-4xl' : 'size-14 text-xl'"
			>
				<img v-if="ward.photo && !photoFailed" :src="ward.photo" alt="" class="size-full object-cover" @error="photoFailed = true" />
				<span v-else aria-hidden="true">{{ ward.initial }}</span>
			</div>
			<div class="min-w-0 flex-1">
				<div v-if="eyebrow" class="mb-1 text-xs font-bold uppercase tracking-[0.08em] text-ink-gray-6">{{ eyebrow }}</div>
				<div class="flex flex-wrap items-center gap-x-3 gap-y-1">
					<h1 class="break-words text-xl-bold text-ink-gray-9 sm:text-2xl-bold">{{ ward.full_name }}</h1>
					<StatusBadge v-if="ward.status" :status="ward.status" :icon="false" />
				</div>
				<div v-if="ward.programme || ward.batch" class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink-gray-7">
					<span v-if="ward.programme">{{ ward.programme }}</span>
					<span v-if="ward.batch" class="rounded-full border border-pp-border bg-surface-gray-1 px-2 py-0.5 text-xs-semibold">
						Batch {{ ward.batch }}
					</span>
				</div>
				<dl v-if="facts.length" class="mt-3 grid grid-cols-2 gap-x-5 gap-y-2 border-t border-pp-border pt-3 sm:flex sm:flex-wrap">
					<div v-for="f in facts" :key="f.label" class="min-w-0">
						<dt class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ f.label }}</dt>
						<dd class="break-words text-sm-semibold text-ink-gray-9">{{ f.value }}</dd>
					</div>
				</dl>
			</div>
		</div>
		<slot name="extra" />
	</section>
</template>

<script setup>
import { computed, ref } from "vue";
import StatusBadge from "./StatusBadge.vue";
import { session } from "../../stores/session";
import { academicYear } from "../../utils/format";

const props = defineProps({
	eyebrow: { type: String, default: "" },
	large: { type: Boolean, default: false },
	// Extra facts before the standard ones: [{ label, value }]
	extraFacts: { type: Array, default: () => [] },
});

const ward = computed(() => session.ward || {});
const photoFailed = ref(false);

const facts = computed(() =>
	[
		...props.extraFacts,
		{ label: "Academic year", value: academicYear(ward.value.academic_year) },
		{ label: "Current term", value: ward.value.term },
	].filter((f) => f.value !== undefined && f.value !== null && f.value !== ""),
);
</script>
