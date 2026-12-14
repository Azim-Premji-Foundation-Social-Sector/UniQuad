<template>
	<div class="mb-1.5 text-xs text-ink-gray-5">
		{{ field.label }}<span v-if="required" class="text-ink-red-4" aria-hidden="true"> *</span>
	</div>
</template>

<script setup>
defineProps({
	field: { type: Object, required: true },
	required: { type: Boolean, default: false },
});
</script>
