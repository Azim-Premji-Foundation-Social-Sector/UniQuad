<template>
	<!-- View as Student: always on top, so the desk user never mistakes this for their own portal -->
	<div class="sp-viewas fixed inset-x-0 top-0 z-50 flex items-center gap-3 px-3 sm:px-5" role="region" aria-label="Student view">
		<span class="lucide-eye size-4 shrink-0" aria-hidden="true" />
		<p class="min-w-0 flex-1 truncate text-sm">
			<span class="font-semibold">Viewing as {{ view.student_name }}</span>
			<span class="sp-viewas-muted"> &middot; {{ view.student_id }}</span>
			<span class="sp-viewas-muted hidden lg:inline">
				&middot; Signed in as {{ view.viewer }}. Actions here are done on this student's record.</span
			>
		</p>
		<button type="button" class="sp-viewas-exit flex shrink-0 items-center gap-1.5 rounded-4 px-3 text-sm font-medium" :disabled="busy" @click="exit">
			<span class="lucide-log-out size-4" aria-hidden="true" />
			{{ busy ? "Exiting…" : "Exit view" }}
		</button>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { session } from "../../stores/session";
import { exitStudentView } from "../../composables/useSignOut";

const view = session.viewAs;
const busy = ref(false);

function exit() {
	busy.value = true;
	exitStudentView();
}
</script>
