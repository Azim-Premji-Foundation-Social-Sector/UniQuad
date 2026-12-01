<template>
	<div class="fp-stack">
		<PageHeader title="Venue Booking" description="Request a room or venue and follow your requests.">
			<template #actions>
				<Button variant="solid" class="fp-btn-brand" icon-left="lucide-plus" label="New booking" :disabled="session.isPreview" @click="creating = true" />
			</template>
		</PageHeader>

		<LoadError v-if="res.error" what="your venue bookings" :error="res.error" :loading="res.loading" @retry="res.reload()" />
		<PageSkeleton v-else-if="res.loading && !res.data" />

		<template v-else-if="res.data">
			<div class="grid grid-cols-2 fp-gap lg:grid-cols-4">
				<KpiTile label="Total bookings" icon="lucide-door-open" :value="counts.total" sub="All your requests" />
				<KpiTile label="Pending" icon="lucide-hourglass" :value="counts.pending" sub="Awaiting allotment" />
				<KpiTile label="Approved" icon="lucide-circle-check" :value="counts.approved" sub="Venue allotted" />
				<KpiTile label="Rejected" icon="lucide-circle-x" :value="counts.rejected" sub="Not allotted" />
			</div>

			<SectionCard title="My bookings" description="Your venue booking requests, newest first." icon="lucide-calendar-check" flush>
				<template #actions>
					<MultiSelect v-model="statuses" class="w-44" :options="statusOptions" placeholder="All statuses" />
				</template>
				<EmptyState
					v-if="!bookings.length"
					icon="lucide-calendar-x"
					title="No venue bookings yet"
					description="You haven't submitted any venue booking requests."
				>
					<template #action><Button icon-left="lucide-plus" label="New booking" :disabled="session.isPreview" @click="creating = true" /></template>
				</EmptyState>
				<EmptyState v-else-if="!rows.length" compact icon="lucide-search-x" title="No bookings with this status">
					<template #action><Button label="Show all" @click="statuses = []" /></template>
				</EmptyState>
				<BookingList v-else :rows="rows" @open="(b) => (viewing = b)" />
			</SectionCard>
		</template>

		<NewBookingDialog v-model:open="creating" @created="onCreated" />
		<BookingDialog :booking="viewing" @close="viewing = null" @cancelled="onCancelled" />
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, MultiSelect } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import KpiTile from "../components/common/KpiTile.vue";
import SectionCard from "../components/common/SectionCard.vue";
import BookingList from "../components/venue/BookingList.vue";
import NewBookingDialog from "../components/venue/NewBookingDialog.vue";
import BookingDialog from "../components/venue/BookingDialog.vue";
import { useVenueBookings } from "../composables/usePortalData";
import { session } from "../stores/session";

const res = useVenueBookings();
const bookings = computed(() => res.data?.bookings || []);
const counts = computed(() => res.data?.counts || {});
const statuses = ref([]);
const statusOptions = [
	{ label: "Pending", value: "Pending Allotment" },
	{ label: "Approved", value: "Allotted" },
	{ label: "Rejected", value: "Rejected" },
	{ label: "Cancelled", value: "Cancelled" },
];
const rows = computed(() => bookings.value.filter((b) => !statuses.value.length || statuses.value.includes(b.status)));

const creating = ref(false);
const viewing = ref(null);
function onCreated() {
	res.reload();
}
function onCancelled() {
	viewing.value = null;
	res.reload();
}
</script>
