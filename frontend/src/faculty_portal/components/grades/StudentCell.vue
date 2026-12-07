<template>
	<!-- Avatar (photo or initial), name and registration ID; masked students have neither -->
	<div class="flex min-w-0 items-center gap-2.5">
		<span class="flex size-8 shrink-0 items-center justify-center overflow-hidden rounded-full bg-fp-accent-soft text-xs font-bold text-fp-accent">
			<img v-if="s.photo && !failed" :src="s.photo" alt="" class="size-full object-cover" @error="failed = true" />
			<span v-else aria-hidden="true">{{ (s.student_name || "?").trim().charAt(0).toUpperCase() }}</span>
		</span>
		<span class="min-w-0">
			<span class="block truncate text-sm-medium text-ink-gray-9">{{ s.student_name }}</span>
			<span class="block truncate font-mono text-xs text-ink-gray-5">{{ s.reg_id }}</span>
		</span>
	</div>
</template>

<script setup>
import { ref } from "vue";

defineProps({ s: { type: Object, required: true } });
const failed = ref(false);
</script>
