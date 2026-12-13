<template>
	<!-- Who the grades belong to: photo, name, programme | term | department | batch, IDs -->
	<section class="sp-card flex flex-wrap items-center gap-4 p-4 sm:px-5" aria-label="Student">
		<div class="flex size-14 shrink-0 items-center justify-center overflow-hidden rounded-full bg-sp-accent-soft text-sp-accent">
			<img v-if="s.photo && !broken" :src="s.photo" alt="" class="size-full object-cover" @error="broken = true" />
			<span v-else class="lucide-user size-7" aria-hidden="true" />
		</div>
		<div class="min-w-0 flex-[1_1_200px]">
			<h2 class="truncate text-xl-semibold text-ink-gray-9">{{ s.full_name || "—" }}</h2>
			<p v-if="meta.length" class="mt-0.5 text-sm text-ink-gray-6">{{ meta.join(" | ") }}</p>
		</div>
		<dl class="flex flex-wrap gap-x-6 gap-y-2 text-sm">
			<div>
				<dt class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Registration no.</dt>
				<dd class="font-semibold text-ink-gray-9">{{ s.student_id || "—" }}</dd>
			</div>
			<div>
				<dt class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Academic year</dt>
				<dd class="font-semibold text-ink-gray-9">{{ academicYear(s.academic_year) || "—" }}</dd>
			</div>
		</dl>
	</section>
</template>

<script setup>
import { computed, ref } from "vue";
import { session } from "../../stores/session";
import { academicYear } from "../../utils/format";

const props = defineProps({
	// the current academic term (get_results → academic_term)
	term: { type: String, default: "" },
});

const s = computed(() => session.student || {});
const broken = ref(false);
const meta = computed(() => [s.value.programme, props.term, s.value.department, s.value.batch ? `Batch ${s.value.batch}` : ""].filter(Boolean));
</script>
