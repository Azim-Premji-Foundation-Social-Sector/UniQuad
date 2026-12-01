<template>
	<!-- The course's scheduled assessments (Exam Assessment Schedule), each with its entry window -->
	<SectionCard title="Assessments" icon="lucide-clipboard-list" :description="description">
		<div v-if="a.listLoading.value" class="grid gap-3 grid-cols-[repeat(auto-fill,minmax(min(100%,270px),1fr))]"><Skeleton v-for="i in 3" :key="i" class="h-36 rounded-6" /></div>
		<LoadError v-else-if="a.listError.value" compact what="the assessments" :error="a.listError.value" @retry="$emit('retry')" />
		<EmptyState
			v-else-if="!items.length"
			compact
			icon="lucide-calendar-x"
			title="No assessments scheduled"
			description="The examination office has not added assessments for this course to an Exam Assessment Schedule yet."
		/>
		<div v-else class="grid gap-3 grid-cols-[repeat(auto-fill,minmax(min(100%,270px),1fr))]">
			<button
				v-for="it in items"
				:key="it.name"
				type="button"
				class="fp-radius flex flex-col gap-3 border p-4 text-left transition-colors hover:border-fp-accent-mid hover:bg-fp-accent-soft"
				:class="it.name === a.current.value ? 'border-fp-accent bg-fp-accent-soft' : 'border-fp-border bg-fp-card'"
				:aria-pressed="it.name === a.current.value"
				@click="$emit('open', it.name)"
			>
				<div class="flex items-start justify-between gap-2">
					<span class="min-w-0">
						<span class="block text-base-semibold text-ink-gray-9">{{ it.label }}</span>
						<span v-if="it.remarks" class="mt-0.5 block text-xs text-ink-gray-5">{{ it.remarks }}</span>
					</span>
					<WindowPill :window="it.window" />
				</div>
				<dl class="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
					<div v-for="f in facts(it)" :key="f[0]">
						<dt class="text-ink-gray-5">{{ f[0] }}</dt>
						<dd class="font-medium text-ink-gray-8">{{ f[1] || "—" }}</dd>
					</div>
				</dl>
			</button>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { Skeleton } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import WindowPill from "./WindowPill.vue";

const props = defineProps({ a: { type: Object, required: true } });
defineEmits(["open", "retry"]);

const items = computed(() => props.a.list.value?.assessments || []);
const description = computed(() => {
	const l = props.a.list.value;
	return l ? [l.course_name, l.term].filter(Boolean).join(" · ") : "";
});
const facts = (it) => [
	["1st Deadline", it.first_deadline],
	["2nd Deadline", it.second_deadline],
	["Assessment Date", it.assessment_date],
	["Marks Entry By", it.marks_deadline],
];
</script>
