<template>
	<!-- First load / ward switch placeholder: banner, KPI row, two cards -->
	<div class="space-y-4" aria-hidden="true">
		<Skeleton class="h-24 w-full rounded-6" />
		<div class="grid grid-cols-2 gap-3 lg:grid-cols-4">
			<Skeleton v-for="i in 4" :key="i" class="h-24 rounded-6" />
		</div>
		<div class="grid gap-4 lg:grid-cols-2">
			<Skeleton class="h-56 rounded-6" />
			<Skeleton class="h-56 rounded-6" />
		</div>
	</div>
</template>

<script setup>
import { Skeleton } from "frappe-ui";
</script>
