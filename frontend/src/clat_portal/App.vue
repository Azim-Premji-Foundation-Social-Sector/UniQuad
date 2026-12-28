<template>
	<!-- FrappeUIProvider once: it renders toasts and dialog.* -->
	<FrappeUIProvider>
		<div class="flex min-h-dvh flex-col text-ink-gray-8">
			<TopBar />
			<!-- the login page runs edge to edge (its welcome band); the portal keeps the page width -->
			<main class="w-full flex-1" :class="portal.token ? 'clat-safe-x mx-auto max-w-7xl px-3 py-5 sm:px-6 sm:py-8' : ''">
				<LoginPage v-if="!portal.token" />
				<div v-else-if="!portal.state && portal.loadError" class="mx-auto max-w-md">
					<SectionCard title="We could not open your admission record">
						<ErrorMessage :message="portal.loadError" />
						<div class="mt-4 flex gap-2">
							<Button variant="solid" label="Try again" icon-left="lucide-refresh-cw" :loading="portal.loading" @click="open" />
							<Button label="Log out" @click="confirmLogout" />
						</div>
					</SectionCard>
				</div>
				<!-- loading: the portal layout in grey (Try again clears the error, so it shows here too) -->
				<PortalSkeleton v-else-if="!portal.state" />
				<PortalLayout v-else>
					<RouterView />
				</PortalLayout>
			</main>
			<footer class="clat-safe-bottom border-t border-outline-gray-1 py-4 text-center text-sm text-ink-gray-5">
				© {{ boot.short_name || "NLSIU" }} Admissions Office
			</footer>
		</div>
	</FrappeUIProvider>
</template>

<script setup>
import { Button, ErrorMessage, FrappeUIProvider } from "frappe-ui";
import { onMounted, watch } from "vue";
import LoginPage from "./components/auth/LoginPage.vue";
import SectionCard from "./components/common/SectionCard.vue";
import TopBar from "./components/layout/TopBar.vue";
import PortalLayout from "./layouts/PortalLayout.vue";
import PortalSkeleton from "./components/layout/PortalSkeleton.vue";
import { ensureAllowedRoute, router } from "./router";
import { boot, confirmLogout, load, portal } from "./stores/portal";
import { notify } from "../shared/clat/notify";

async function open() {
	const restored = await load();
	if (restored) {
		router.push({ name: "form" });
		notify.info("We put back what you had typed. Click Save draft to keep it.");
	}
}

// Logging in (AuthCard) loads the record; every new record re-checks the open step.
watch(() => portal.state, (s) => s && ensureAllowedRoute());
onMounted(() => portal.token && open());
</script>
