<template>
	<!-- Maroon bar across the top (as Pathways): menu (phones), logo + name, candidate search, user menu -->
	<header class="clat-office-topbar relative flex min-h-12 shrink-0 items-center gap-2 bg-clat-accent px-2 text-clat-on-accent shadow-sm sm:gap-4 sm:px-4">
		<button type="button" class="flex size-9 shrink-0 items-center justify-center rounded-md hover:bg-white/10 md:hidden" aria-label="Open menu" @click="emit('menu')">
			<span class="lucide-menu size-5" aria-hidden="true" />
		</button>
		<RouterLink :to="{ name: 'dashboard' }" class="flex min-w-0 items-center gap-2.5">
			<span class="flex size-7 shrink-0 items-center justify-center overflow-hidden rounded-md bg-white text-clat-accent">
				<img v-if="appearance.app_logo" :src="appearance.app_logo" alt="" class="size-full object-contain p-0.5" />
				<span v-else class="lucide-scale size-4" aria-hidden="true" />
			</span>
			<span class="clat-heading truncate text-lg font-bold tracking-tight">{{ appearance.app_name }}</span>
		</RouterLink>

		<div class="flex-1" />

		<form class="hidden sm:block sm:w-72" role="search" @submit.prevent="search">
			<label class="relative block">
				<span class="sr-only">Search candidates</span>
				<span class="lucide-search pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 opacity-70" aria-hidden="true" />
				<input
					v-model="query"
					type="search"
					placeholder="Search candidates..."
					class="h-8 w-full rounded-md border border-white/25 bg-white/10 pl-8 pr-2 text-sm text-white placeholder-white/70 focus:border-white/60 focus:bg-white/15 focus:outline-none focus:ring-0"
				/>
			</label>
		</form>

		<Dropdown :options="menu" placement="right">
			<button type="button" class="flex items-center gap-2 rounded-md px-1.5 py-1 hover:bg-white/10" aria-label="Account menu">
				<span class="flex size-7 items-center justify-center rounded-full bg-white text-sm font-bold text-clat-accent">{{ initial }}</span>
				<span class="hidden max-w-[160px] truncate text-sm font-semibold sm:inline">{{ name }}</span>
				<span class="lucide-chevron-down hidden size-4 opacity-80 sm:inline" aria-hidden="true" />
			</button>
		</Dropdown>
	</header>
</template>

<script setup>
import { Dropdown } from "frappe-ui";
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { session } from "../stores/session";
import { appearance } from "../utils/theme";

const emit = defineEmits(["menu", "logout"]);
const router = useRouter();
const query = ref("");
const name = computed(() => session.boot.user.full_name || session.boot.user.name);
const initial = computed(() => (name.value || "?").trim().charAt(0).toUpperCase());
const menu = computed(() => [
	// a new tab, so the office app stays open
	{ label: "Open the desk", icon: "lucide-external-link", onClick: () => window.open("/desk", "_blank", "noopener") },
	{ label: "Log out", icon: "lucide-log-out", onClick: () => emit("logout") },
]);

function search() {
	const q = query.value.trim();
	router.push({ name: "candidates", query: q ? { q } : {} });
	query.value = "";
}
</script>
