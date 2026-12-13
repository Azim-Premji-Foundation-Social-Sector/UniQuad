<template>
	<SectionCard
		title="Undertakings"
		description="Download each form, sign it and upload the signed copy (or agree online where asked). The Admissions Office checks each one."
	>
		<div class="space-y-3">
			<UndertakingCard v-for="u in portal.state.undertakings" :key="u.name" :u="u" />
		</div>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import UndertakingCard from "../components/documents/UndertakingCard.vue";
import { portal } from "../stores/portal";
</script>
