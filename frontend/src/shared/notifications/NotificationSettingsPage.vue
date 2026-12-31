<template>
	<!-- /<portal>/notifications/settings -->
	<div class="mx-auto flex max-w-3xl flex-col gap-4">
		<div class="flex flex-wrap items-start justify-between gap-3">
			<div>
				<h1 class="text-xl font-semibold text-ink-gray-9">Notification settings</h1>
				<p class="mt-0.5 text-p-sm text-ink-gray-5">Choose which of your devices get alerts from the {{ appName }}.</p>
			</div>
			<RouterLink :to="centreRoute" class="nt-accent-text inline-flex items-center gap-1 py-1 text-sm font-semibold hover:underline">
				<span class="lucide-arrow-left size-4" aria-hidden="true" />Notifications
			</RouterLink>
		</div>
		<PushSettings :portal="portal" :user="user" :app-name="appName" />
	</div>
</template>

<script setup>
import PushSettings from "./PushSettings.vue";

defineProps({
	portal: { type: String, required: true },
	user: { type: String, default: "" },
	appName: { type: String, required: true },
	centreRoute: { type: [String, Object], required: true },
});
</script>
