<template>
	<!-- Pathways layout: maroon top bar, white menu on the left, pages on a light grey background -->
	<div class="flex h-dvh flex-col overflow-hidden bg-surface-gray-1 text-ink-gray-8">
		<OfficeTopBar @menu="menuOpen = true" @logout="logout" />
		<div class="flex min-h-0 flex-1">
			<div class="hidden h-full shrink-0 border-r border-outline-gray-2 md:block">
				<OfficeSidebar v-model:expanded="expanded" collapsible />
			</div>
			<main class="relative min-w-0 flex-1 overflow-y-auto overscroll-contain">
				<div v-if="nav.to" class="clat-nav-progress" role="progressbar" aria-label="Loading the page" />
				<div class="clat-office-page px-4 sm:px-6"><slot /></div>
			</main>
		</div>

		<!-- Phones: the same menu as a drawer from the left -->
		<div v-if="menuOpen" class="fixed inset-0 z-40 flex md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
			<div class="clat-office-drawer flex h-full w-72 max-w-[85vw] flex-col bg-surface-base shadow-2xl">
				<div class="flex h-12 shrink-0 items-center justify-between border-b border-outline-gray-1 px-4">
					<span class="clat-heading text-base font-bold text-ink-gray-9">CLAT Admissions</span>
					<button type="button" class="flex size-9 items-center justify-center rounded-md text-ink-gray-5 hover:bg-surface-gray-2" aria-label="Close menu" @click="menuOpen = false">
						<span class="lucide-x size-5" aria-hidden="true" />
					</button>
				</div>
				<div class="min-h-0 flex-1 [&>nav]:w-full"><OfficeSidebar @navigate="menuOpen = false" /></div>
			</div>
			<button type="button" class="flex-1 bg-black/40" aria-label="Close menu" @click="menuOpen = false" />
		</div>
	</div>
</template>

<script setup>
import { ref, watch } from "vue";
import { useRoute } from "vue-router";
import OfficeSidebar from "./OfficeSidebar.vue";
import OfficeTopBar from "./OfficeTopBar.vue";
import { nav } from "../router";
import { officeApi } from "../services/office";

const route = useRoute();
const menuOpen = ref(false);
const expanded = ref(localStorage.getItem("clat_office_menu") !== "collapsed");
watch(expanded, (v) => localStorage.setItem("clat_office_menu", v ? "open" : "collapsed"));
watch(() => route.fullPath, () => (menuOpen.value = false));

async function logout() {
	try {
		await officeApi.logout();
	} finally {
		window.location.href = "/login";
	}
}
</script>
