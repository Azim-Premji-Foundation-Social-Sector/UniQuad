<template>
	<!-- Venue Booking: request a venue (form) and follow the requests (history with status tabs).
	     ?status=pending|approved|rejected|cancelled opens a tab. -->
	<div class="space-y-4">
		<PageHeader title="Venue Booking" description="Request a room or venue and follow your requests." />
		<PageSkeleton v-if="page.loading && !data" :blocks="['form-6', 'list-4']" what="venue booking" />
		<LoadError v-else-if="page.error && !data" what="your venue bookings" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<div v-if="lastRef" class="sp-card flex items-start gap-2.5 border-sp-success bg-sp-success-soft px-4 py-3 text-sm text-ink-gray-8" role="status">
				<span class="lucide-circle-check mt-0.5 size-4 shrink-0 text-sp-success" aria-hidden="true" />
				<span class="min-w-0 flex-1">Booking submitted successfully! Reference: <strong class="break-all">{{ lastRef }}</strong></span>
				<Button variant="ghost" icon="lucide-x" aria-label="Dismiss" @click="lastRef = ''" />
			</div>

			<VenueBookingForm :venue-types="data.venue_types" @created="onCreated" />

			<SectionCard id="vb-history" title="My Booking History" icon="lucide-history" flush>
				<template #actions>
					<span class="rounded-full bg-sp-accent-soft px-2.5 py-0.5 text-sm-semibold text-sp-accent" :aria-label="`${rows.length} bookings shown`">{{ rows.length }}</span>
				</template>
				<div class="sp-scroll-x border-b border-sp-border px-3 py-2">
					<div class="flex gap-1.5" role="tablist" aria-label="Filter by status">
						<button
							v-for="t in tabs"
							:key="t.key"
							type="button"
							role="tab"
							:aria-selected="tab === t.key"
							class="tab-chip"
							:class="tab === t.key ? 'bg-sp-accent text-sp-on-accent' : 'bg-surface-gray-2 text-ink-gray-7'"
							@click="setTab(t.key)"
						>
							<span :class="[t.icon, 'size-3.5']" aria-hidden="true" />{{ t.label }}
							<span class="tabular-nums opacity-80">{{ t.count }}</span>
						</button>
					</div>
				</div>
				<EmptyState v-if="!data.bookings.length" compact icon="lucide-door-open" title="No bookings yet" description="Use the form above to request a venue." />
				<EmptyState v-else-if="!rows.length" compact icon="lucide-filter-x" title="No matching bookings" description="Try selecting a different status tab.">
					<template #action><Button label="Show all" @click="setTab('all')" /></template>
				</EmptyState>
				<VenueBookingList v-else :rows="rows" :busy="busy" @attach="pickAttachment" @cancel="confirmCancel" />
			</SectionCard>
			<input ref="attachInput" type="file" class="hidden" :accept="ATTACHMENT_ACCEPT" @change="onAttachment" />
		</template>
	</div>
</template>

<script setup>
import { computed, nextTick, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, dialog } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import SectionCard from "../components/common/SectionCard.vue";
import VenueBookingForm from "../components/services/VenueBookingForm.vue";
import VenueBookingList from "../components/services/VenueBookingList.vue";
import { servicesApi } from "../services/services";
import { errorMessage, notify } from "../utils/notify";
import { ATTACHMENT_ACCEPT, checkAttachment } from "../utils/services";

const route = useRoute();
const router = useRouter();
const page = servicesApi.venueBookings();
const data = computed(() => page.data);

// Status tabs (the old page's All / Pending / Approved / Rejected / Cancelled)
const TABS = [
	{ key: "all", label: "All", icon: "lucide-list", status: null, count: "total" },
	{ key: "pending", label: "Pending", icon: "lucide-hourglass", status: "Pending Allotment", count: "pending" },
	{ key: "approved", label: "Approved", icon: "lucide-circle-check", status: "Allotted", count: "approved" },
	{ key: "rejected", label: "Rejected", icon: "lucide-circle-x", status: "Rejected", count: "rejected" },
	{ key: "cancelled", label: "Cancelled", icon: "lucide-ban", status: "Cancelled", count: "cancelled" },
];
const tabs = computed(() => TABS.map((t) => ({ ...t, count: data.value?.counts?.[t.count] ?? 0 })));
const tab = computed(() => (TABS.some((t) => t.key === route.query.status) ? route.query.status : "all"));
function setTab(key) {
	const query = { ...route.query };
	if (key === "all") delete query.status;
	else query.status = key;
	router.replace({ query });
}
const rows = computed(() => {
	const status = TABS.find((t) => t.key === tab.value)?.status;
	return (data.value?.bookings || []).filter((b) => !status || b.status === status);
});

const lastRef = ref("");
async function onCreated(name) {
	lastRef.value = name || "";
	notify.success("Venue booking request submitted");
	page.reload();
	await nextTick();
	document.getElementById("vb-history")?.scrollIntoView({ behavior: "smooth", block: "start" });
}

const busy = ref("");
function confirmCancel(b) {
	dialog.danger({
		title: "Cancel Booking?",
		message: `This will cancel your venue request "${b.event_name}" (${b.name}). The action cannot be undone.`,
		confirmLabel: "Yes, Cancel",
		cancelLabel: "Keep It",
		onConfirm: async () => {
			busy.value = b.name;
			try {
				await servicesApi.cancelVenueBooking(b.name);
				notify.success("Booking cancelled");
				page.reload();
			} catch (err) {
				throw new Error(errorMessage(err, "Couldn't cancel the booking. Please try again."));
			} finally {
				busy.value = "";
			}
		},
	});
}

// Upload / replace the attachment of a Pending booking
const attachInput = ref(null);
let attachTarget = null;
function pickAttachment(b) {
	attachTarget = b;
	attachInput.value?.click();
}
async function onAttachment(e) {
	const file = e.target.files?.[0];
	e.target.value = "";
	const b = attachTarget;
	attachTarget = null;
	if (!file || !b) return;
	const problem = checkAttachment(file);
	if (problem) return notify.error(problem);
	busy.value = b.name;
	try {
		const url = await servicesApi.uploadPrivateFile(file);
		await servicesApi.updateVenueAttachment(b.name, url);
		notify.success("Attachment updated");
		page.reload();
	} catch (err) {
		notify.error(err, "Failed to save the attachment.");
	} finally {
		busy.value = "";
	}
}
</script>

<style scoped>
.tab-chip {
	display: inline-flex;
	min-height: 40px;
	flex-shrink: 0;
	align-items: center;
	gap: 0.375rem;
	border-radius: 999px;
	padding: 0 0.875rem;
	font-size: 0.8125rem;
	font-weight: 500;
	white-space: nowrap;
	touch-action: manipulation;
	user-select: none;
}
</style>
