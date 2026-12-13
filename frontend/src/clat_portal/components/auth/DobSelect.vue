<template>
	<!-- Date of birth as Day / Month / Year lists: a date picker opens on today's month and makes
	     candidates scroll back years. v-model: { d, m, y } (strings, "" while not chosen). -->
	<fieldset>
		<legend class="mb-1.5 text-sm text-ink-gray-6">Date of birth</legend>
		<div class="grid grid-cols-[1fr_1.6fr_1.2fr] gap-2">
			<select v-for="part in parts" :key="part.key" v-model="model[part.key]" :aria-label="part.label" :autocomplete="part.auto" class="clat-select">
				<option value="">{{ part.label }}</option>
				<option v-for="[value, label] in part.options" :key="value" :value="value">{{ label }}</option>
			</select>
		</div>
		<p class="mt-1 text-xs text-ink-gray-5">As given in your CLAT application.</p>
	</fieldset>
</template>

<script setup>
const model = defineModel({ type: Object, required: true });

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const pad = (n) => String(n).padStart(2, "0");
const top = new Date().getFullYear() - 15;
const parts = [
	{ key: "d", label: "Day", auto: "bday-day", options: Array.from({ length: 31 }, (_x, i) => [pad(i + 1), String(i + 1)]) },
	{ key: "m", label: "Month", auto: "bday-month", options: MONTHS.map((m, i) => [pad(i + 1), m]) },
	{ key: "y", label: "Year", auto: "bday-year", options: Array.from({ length: top - 1950 + 1 }, (_x, i) => [String(top - i), String(top - i)]) },
];
</script>
