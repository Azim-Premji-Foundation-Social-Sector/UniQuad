<template>
	<!-- Every section is switched off in Parent Portal Settings > Menu Visibility -->
	<div class="pp-card">
		<EmptyState icon="lucide-shield-check" title="The Parent Portal is not available right now" description="Please check back later or contact the Registrar's Office." />
	</div>
</template>

<script setup>
import EmptyState from "../components/common/EmptyState.vue";
</script>
