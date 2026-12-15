<template>
	<!-- While the admission record loads: the portal's own layout (PortalLayout) in grey, so nothing
	     jumps when it arrives. The Application Form step gets a form-shaped placeholder. -->
	<div class="grid gap-5 lg:grid-cols-[290px_minmax(0,1fr)] lg:items-start">
		<aside class="min-w-0 space-y-4" aria-hidden="true">
			<!-- ProfileCard -->
			<section class="rounded-6 border border-outline-gray-1 bg-surface-base p-4 shadow-sm">
				<div class="flex items-center gap-3">
					<Skeleton class="size-10 shrink-0 rounded-full" />
					<div class="min-w-0 flex-1 space-y-2">
						<Skeleton class="h-4 w-36" />
						<Skeleton class="h-3 w-20" />
					</div>
				</div>
				<div class="mt-4 grid grid-cols-3 gap-2 border-t border-outline-gray-1 pt-3 lg:grid-cols-1">
					<div v-for="i in 3" :key="i" class="space-y-1 lg:flex lg:justify-between lg:space-y-0">
						<Skeleton class="h-3 w-20" />
						<Skeleton class="h-3 w-16" />
					</div>
				</div>
			</section>
			<!-- TabNav -->
			<nav class="flex gap-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base p-2 shadow-sm lg:flex-col">
				<div v-for="i in 7" :key="i" class="flex shrink-0 items-center gap-2 px-3 py-2">
					<Skeleton class="size-4 rounded-2" />
					<Skeleton class="h-3.5" :class="i % 2 ? 'w-24' : 'w-16'" />
				</div>
			</nav>
			<!-- ProcessSteps (large screens) -->
			<section class="hidden rounded-6 border border-outline-gray-1 bg-surface-base p-4 shadow-sm lg:block">
				<Skeleton class="mb-4 h-3 w-36" />
				<div v-for="i in 5" :key="i" class="flex gap-3 pb-4 last:pb-0">
					<Skeleton class="size-7 shrink-0 rounded-full" />
					<div class="flex-1 space-y-1.5">
						<Skeleton class="h-3.5 w-32" />
						<Skeleton class="h-3 w-40" />
					</div>
				</div>
			</section>
		</aside>
		<section class="min-w-0 rounded-6 border border-outline-gray-1 bg-surface-base p-4 shadow-sm sm:p-6">
			<Skeleton class="mb-5 h-6 w-48" aria-hidden="true" />
			<FormSkeleton v-if="onForm" :sections="3" :fields="6" label="Loading your application form…" />
			<div v-else role="status" aria-busy="true" class="space-y-3">
				<span class="sr-only">Loading your admission record…</span>
				<Skeleton class="h-4 w-full max-w-xl" />
				<Skeleton class="h-4 w-3/4 max-w-lg" />
				<Skeleton class="mt-4 h-28 w-full" />
				<Skeleton class="h-28 w-full" />
			</div>
		</section>
	</div>
</template>

<script setup>
import { Skeleton } from "frappe-ui";
import FormSkeleton from "../../../shared/clat/FormSkeleton.vue";

// read the address bar: on the first paint the router may not have resolved the route yet
const onForm = /\/clat-admission\/form\/?$/.test(window.location.pathname);
</script>
