<template>
	<div class="fp-stack">
		<PageHeader title="Helpdesk" description="Raise and follow your support tickets." />
		<div class="fp-card relative overflow-hidden" :style="{ height: `max(520px, calc(100dvh - var(--fp-nav-h) - 10rem))` }">
			<div v-if="!ready" class="absolute inset-0 flex flex-col items-center justify-center gap-3 text-ink-gray-5" role="status">
				<span class="lucide-loader-circle size-8 animate-spin text-fp-accent" aria-hidden="true" />
				<p class="text-sm">Loading Helpdesk…</p>
			</div>
			<iframe v-if="src" ref="frame" :src="src" title="Helpdesk" class="size-full border-0 bg-fp-card" @load="onLoad" />
		</div>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import PageHeader from "../components/common/PageHeader.vue";
import { safeHelpdeskPath, useHelpdeskFrame } from "../composables/useHelpdeskFrame";
import { session } from "../stores/session";

const route = useRoute();
const router = useRouter();
const base = session.helpdeskPath || "/helpdesk/my-tickets";

// ?hd=<path> (where the frame was) wins over ?ticket=<id> (a link to one ticket)
const saved = safeHelpdeskPath(String(route.query.hd || ""));
const ticket = String(route.query.ticket || "");
const src = saved || (ticket ? `${base}/${encodeURIComponent(ticket)}` : base);

const frame = ref(null);
const { ready, onLoad } = useHelpdeskFrame(frame, {
	onRoute(path) {
		const query = { ...route.query };
		delete query.ticket;
		if (path === base) delete query.hd;
		else query.hd = path;
		router.replace({ query });
	},
});
</script>
