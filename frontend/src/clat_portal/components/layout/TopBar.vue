<template>
	<!-- clat-safe-top: under the notch / status bar (viewport-fit=cover), the bar's colour fills it -->
	<header class="clat-safe-top bg-clat-accent text-clat-on-accent">
		<div class="clat-safe-x mx-auto flex max-w-7xl items-center justify-between gap-3 px-3 py-3 sm:px-6">
			<div class="min-w-0">
				<!-- phones: the short name (the full one was cut off); the full name from sm up -->
				<div class="clat-serif truncate text-lg-semibold sm:hidden" :title="boot.university_name">{{ boot.short_name || boot.university_name }}</div>
				<div class="clat-serif hidden truncate text-xl-semibold sm:block">{{ boot.university_name }}</div>
				<div class="text-sm opacity-80">CLAT Admission · Online Verification</div>
			</div>
			<div class="flex shrink-0 items-center gap-3">
				<a
					v-if="boot.admissions_email"
					class="hidden text-sm underline-offset-2 opacity-90 hover:underline md:inline"
					:href="`mailto:${boot.admissions_email}`"
				>{{ boot.admissions_email }}</a>
				<button
					v-if="portal.token"
					type="button"
					class="clat-topbtn clat-press flex min-h-9 items-center gap-1.5 rounded-4 px-3 py-1.5 text-sm-medium"
					@click="confirmLogout"
				>
					<span class="lucide-log-out size-4" aria-hidden="true" />
					Log out
				</button>
			</div>
		</div>
	</header>
</template>

<script setup>
import { boot, confirmLogout, portal } from "../../stores/portal";
</script>
