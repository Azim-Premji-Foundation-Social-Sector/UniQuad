<template>
	<!-- Karnataka Students category: schools / colleges attended in Karnataka (portal.draft.schooling) -->
	<div class="border-t border-outline-gray-1 pt-4" :data-error="portal.errors.schooling ? 1 : undefined">
		<h3 class="text-lg-semibold text-ink-gray-9">Schooling in Karnataka (Karnataka Students category)</h3>
		<p class="mb-3 mt-1 text-p-sm text-ink-gray-5">At least {{ minYears }} years of study in Karnataka in recognised schools / colleges.</p>
		<div class="space-y-3">
			<div
				v-for="(row, i) in rows"
				:key="i"
				class="grid gap-2 rounded-4 bg-surface-gray-1 p-3 sm:grid-cols-[2fr_1.2fr_1fr_1fr_auto] sm:items-end"
			>
				<FormControl v-model="row.institution_name" label="School / college" :disabled="!editable" />
				<FormControl v-model="row.city" label="City" :disabled="!editable" />
				<FormControl v-model="row.year_of_joining" label="Joined (year)" inputmode="numeric" maxlength="4" :disabled="!editable" />
				<FormControl v-model="row.year_of_leaving" label="Left (year)" inputmode="numeric" maxlength="4" :disabled="!editable" />
				<Button v-if="editable" icon="lucide-trash-2" variant="ghost" aria-label="Remove this school" @click="rows.splice(i, 1)" />
			</div>
		</div>
		<ErrorMessage v-if="portal.errors.schooling" class="mt-2" :message="portal.errors.schooling" />
		<Button v-if="editable" class="mt-3" icon-left="lucide-plus" label="Add school" @click="rows.push({ institution_name: '', city: '', year_of_joining: '', year_of_leaving: '' })" />
	</div>
</template>

<script setup>
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { computed } from "vue";
import { portal } from "../../stores/portal";

defineProps({ editable: { type: Boolean, default: false } });
const rows = computed(() => portal.draft.schooling);
const minYears = computed(() => portal.state.karnataka_min_years);
</script>
