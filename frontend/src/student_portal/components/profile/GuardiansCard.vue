<template>
	<SectionCard title="Parent / Guardian" icon="lucide-users">
		<template #actions>
			<Button size="sm" icon-left="lucide-user-plus" label="Add Guardian" @click="adding = true" />
		</template>
		<ul v-if="guardians.length" class="space-y-2.5">
			<li v-for="g in guardians" :key="g.name" class="flex gap-3 rounded-5 border border-sp-border p-3">
				<span class="flex size-10 shrink-0 items-center justify-center rounded-full bg-sp-accent-soft text-base-semibold text-sp-accent" aria-hidden="true">
					{{ (g.full_name || "P")[0].toUpperCase() }}
				</span>
				<div class="min-w-0 space-y-0.5 text-sm">
					<p class="flex flex-wrap items-center gap-2">
						<span class="break-words text-sm-semibold text-ink-gray-9">{{ g.full_name }}</span>
						<StatusBadge v-if="g.relation" :status="g.relation" tone="neutral" :icon="false" />
					</p>
					<p v-if="g.phone" class="flex items-center gap-1.5 text-ink-gray-7"><span class="lucide-phone size-3.5 shrink-0" aria-hidden="true" /><a :href="`tel:${g.phone}`" class="break-all">{{ g.phone }}</a></p>
					<p v-if="g.email" class="flex items-center gap-1.5 text-ink-gray-7"><span class="lucide-mail size-3.5 shrink-0" aria-hidden="true" /><span class="break-all">{{ g.email }}</span></p>
					<p v-if="g.occupation" class="flex items-center gap-1.5 text-ink-gray-7"><span class="lucide-briefcase size-3.5 shrink-0" aria-hidden="true" />{{ g.occupation }}</p>
				</div>
			</li>
		</ul>
		<EmptyState v-else compact icon="lucide-users" title="No guardians added yet." />
		<AddGuardianDialog v-model:open="adding" :relations="relations" @added="(list) => $emit('changed', list)" />
	</SectionCard>
</template>

<script setup>
import { ref } from "vue";
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import AddGuardianDialog from "./AddGuardianDialog.vue";

defineProps({
	// [{ name, full_name, relation, phone, email, occupation }]
	guardians: { type: Array, default: () => [] },
	// Student Parent relation options
	relations: { type: Array, default: () => [] },
});
defineEmits(["changed"]);

const adding = ref(false);
</script>
