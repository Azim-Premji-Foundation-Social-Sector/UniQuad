<template>
	<!-- The Helpdesk app in a frame (as the old support page). Deep links: ?ticket=<id> opens a
	     ticket, ?new=1 the new-ticket form; a transcript payment returns to ?new=1&payment_ref=<txn>,
	     which is handed to the Helpdesk form (it checks the payment itself). ?hd=<path> remembers
	     where the frame was, so a refresh reopens it. -->
	<div class="sp-stack">
		<PageHeader title="Helpdesk" description="Raise and follow your support tickets." />
		<!-- View as Student: the frame would open as the signed-in desk user (their tickets) -->
		<div v-if="session.viewAs" class="sp-card">
			<EmptyState
				icon="lucide-headset"
				title="Helpdesk isn't shown in student view"
				description="The Helpdesk opens with the signed-in account, so it would list your own tickets, not the student's. Open the Helpdesk desk to see the student's tickets."
			/>
		</div>
		<div v-else class="sp-card relative overflow-hidden" :style="{ height: 'max(520px, calc(100dvh - var(--sp-nav-h, 62px) - 10rem))' }">
			<!-- Ticket-list placeholder until the Helpdesk frame has loaded -->
			<div v-if="!ready" class="absolute inset-0 z-[1] overflow-hidden bg-sp-card p-3 sm:p-4">
				<PageSkeleton :blocks="['toolbar', 'list-6']" what="Helpdesk" />
			</div>
			<iframe v-if="src" ref="frame" :src="src" title="Helpdesk" class="size-full border-0 bg-sp-card" @load="onLoad" />
		</div>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import EmptyState from "../components/common/EmptyState.vue";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import { safeHelpdeskPath, useHelpdeskFrame } from "../composables/useHelpdeskFrame";
import { session } from "../stores/session";

const route = useRoute();
const router = useRouter();
const base = session.helpdeskPath || "/helpdesk/my-tickets";
const q = (key) => String(route.query[key] || "");

function startPath() {
	const saved = safeHelpdeskPath(q("hd"));
	if (saved) return saved;
	if (q("ticket")) return `${base}/${encodeURIComponent(q("ticket"))}`;
	if (q("new")) {
		const ref = q("payment_ref");
		return `${base}/new${ref ? `?payment_ref=${encodeURIComponent(ref)}` : ""}`;
	}
	return base;
}
const src = session.viewAs ? "" : startPath();

const frame = ref(null);
const { ready, onLoad } = useHelpdeskFrame(frame, {
	fontUrl: session.settings?.font_google_url || "",
	onRoute(framePath) {
		// Never remember a payment reference: a refresh must not hand it over again
		const path = framePath.replace(/([?&])payment_ref=[^&#]*&?/, "$1").replace(/[?&](#|$)/, "$1");
		// The frame's route replaces the deep-link parameters (payment_ref is handed over only once)
		const query = { ...route.query };
		delete query.ticket;
		delete query.new;
		delete query.payment_ref;
		if (path === base) delete query.hd;
		else query.hd = path;
		router.replace({ query });
	},
});
</script>
