<template>
	<!-- An administrator with no Faculty record of their own sees a faculty member's portal -->
	<div v-if="!dismissed" class="mb-4 flex items-start gap-3 rounded-5 border border-fp-info bg-fp-info-soft px-4 py-3 text-sm text-ink-gray-8" role="status">
		<span class="lucide-eye mt-0.5 size-4 shrink-0 text-fp-info" aria-hidden="true" />
		<p class="min-w-0 flex-1">
			<strong class="font-semibold">Admin preview.</strong>
			You are viewing the portal as <strong class="font-semibold">{{ session.user.full_name }}</strong>. Your account has no
			linked Faculty record; <a href="/app/faculty" class="font-semibold text-fp-info underline">link one</a> to sign in as yourself.
			Saving attendance, grades and bookings is turned off here.
		</p>
		<button type="button" class="shrink-0 rounded-3 p-1 text-ink-gray-5 hover:bg-surface-gray-2" aria-label="Dismiss" @click="dismissed = true">
			<span class="lucide-x size-4" aria-hidden="true" />
		</button>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { session } from "../../stores/session";

const dismissed = ref(false);
</script>
