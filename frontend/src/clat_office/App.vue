<template>
	<FrappeUIProvider>
		<!-- before the app opens: a centred loader (same as the page shell's), or the error with Try again -->
		<div v-if="!session.ready" class="flex min-h-dvh items-center justify-center px-4">
			<SectionCard v-if="session.error" title="We could not open the CLAT office" class="w-full max-w-md">
				<ErrorMessage :message="session.error" />
				<Button class="mt-4" variant="solid" label="Try again" icon-left="lucide-refresh-cw" @click="loadBoot" />
			</SectionCard>
			<div v-else class="flex flex-col items-center gap-3.5 text-sm text-ink-gray-7" role="status" aria-live="polite">
				<span class="size-7 animate-spin rounded-full border-[3px] border-clat-accent/15 border-t-clat-accent motion-reduce:[animation-duration:2.4s]" aria-hidden="true" />
				<span>Loading the CLAT office…</span>
			</div>
		</div>
		<OfficeLayout v-else>
			<!-- recordKey: Programmes, Undertakings… share one route, and each is its own page -->
			<RouterView :key="`${String($route.name)}:${$route.params.recordKey || ''}:${$route.params.name || ''}`" />
		</OfficeLayout>
	</FrappeUIProvider>
</template>

<script setup>
import { Button, ErrorMessage, FrappeUIProvider } from "frappe-ui";
import { onMounted } from "vue";
import SectionCard from "./components/common/SectionCard.vue";
import OfficeLayout from "./layouts/OfficeLayout.vue";
import { preloadPages } from "./router";
import { loadBoot, session } from "./stores/session";

onMounted(async () => {
	await loadBoot();
	if (session.ready) preloadPages();
});
</script>
