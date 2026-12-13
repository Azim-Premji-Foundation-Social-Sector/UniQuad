<template>
	<!-- Candidate card, the steps and the progress on the left (top on phones); the open step on the right -->
	<div class="grid gap-5 lg:grid-cols-[290px_minmax(0,1fr)] lg:items-start">
		<aside class="min-w-0 space-y-4 lg:sticky lg:top-4">
			<ProfileCard :profile="portal.state.profile" />
			<TabNav />
			<ProcessSteps class="hidden lg:block" />
		</aside>
		<div class="min-w-0">
			<slot />
		</div>
	</div>
</template>

<script setup>
import ProcessSteps from "../components/layout/ProcessSteps.vue";
import ProfileCard from "../components/layout/ProfileCard.vue";
import TabNav from "../components/layout/TabNav.vue";
import { portal } from "../stores/portal";
</script>
