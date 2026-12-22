<template>
	<header class="bg-clat-accent text-clat-on-accent">
		<div class="mx-auto flex max-w-7xl items-center justify-between gap-3 px-3 py-3 sm:px-6">
			<div class="min-w-0">
				<div class="clat-serif truncate text-lg-semibold sm:text-xl-semibold">{{ boot.university_name }}</div>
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
					class="clat-topbtn flex items-center gap-1.5 rounded-4 px-3 py-1.5 text-sm-medium"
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
