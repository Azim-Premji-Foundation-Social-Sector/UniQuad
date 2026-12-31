<template>
	<div class="fp-stack">
		<PageHeader title="Settings" description="How the portal looks and what your dashboard shows." />

		<PreferencesCard v-if="hasPreferences()" />
		<div v-else class="fp-card">
			<EmptyState icon="lucide-sliders-horizontal" title="Nothing to change here" description="Your institution hasn't made any portal settings available to change." />
		</div>
	</div>
</template>

<script setup>
import PageHeader from "../components/common/PageHeader.vue";
import EmptyState from "../components/common/EmptyState.vue";
import PreferencesCard from "../components/profile/PreferencesCard.vue";
import { hasPreferences } from "../utils/prefs";
</script>
