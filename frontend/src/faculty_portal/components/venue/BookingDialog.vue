<template>
	<!-- One booking in full (multi-day end dates included); Cancel while it is still pending -->
	<Dialog :open="!!booking" title="Booking details" size="lg" @update:open="(v) => !v && $emit('close')">
		<dl v-if="booking" class="divide-y divide-[var(--fp-border)] text-sm">
			<div v-for="r in details" :key="r.label" class="flex gap-3 py-2.5">
				<dt class="flex w-36 shrink-0 items-center gap-2 text-ink-gray-5"><span :class="[r.icon, 'size-4']" aria-hidden="true" />{{ r.label }}</dt>
				<dd class="min-w-0 flex-1 whitespace-pre-line break-words text-ink-gray-9">
					<StatusBadge v-if="r.badge" :status="booking.status" :label="booking.status_label" />
					<template v-else>{{ r.value || "—" }}</template>
				</dd>
			</div>
		</dl>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button
					v-if="booking?.can_cancel"
					theme="red"
					icon-left="lucide-ban"
					label="Cancel booking"
					:loading="cancelling"
					:disabled="session.isPreview"
					@click="confirmCancel"
				/>
				<Button label="Close" @click="$emit('close')" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, Dialog, dialog, toast } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import { facultyPortalApi } from "../../services/facultyPortal";
import { errorMessage } from "../../utils/notify";
import { session } from "../../stores/session";

const props = defineProps({
	booking: { type: Object, default: null }, // a get_my_venue_bookings() row, or null (closed)
});
const emit = defineEmits(["close", "cancelled"]);

const details = computed(() => {
	const b = props.booking || {};
	return [
		{ label: "Event", icon: "lucide-calendar", value: b.event_name },
		{ label: "Venue", icon: "lucide-door-open", value: [b.venue_name, b.venue_type].filter(Boolean).join(" · ") },
		{ label: "Starts", icon: "lucide-clock", value: b.start_fmt },
		{ label: "Ends", icon: "lucide-clock-4", value: b.end_fmt },
		{ label: "Attendees", icon: "lucide-users", value: String(b.attendees ?? "") },
		{ label: "Status", icon: "lucide-info", badge: true },
		{ label: "Description", icon: "lucide-text", value: b.reason },
		{ label: "Admin remarks", icon: "lucide-message-square", value: b.admin_remarks },
	];
});

const cancelling = ref(false);
function confirmCancel() {
	dialog.danger({
		title: "Cancel this booking?",
		message: `Your request for ${props.booking.venue_name} will be withdrawn.`,
		confirmLabel: "Cancel booking",
		cancelLabel: "Keep it",
		onConfirm: async () => {
			cancelling.value = true;
			try {
				await facultyPortalApi.cancelVenueBooking(props.booking.name);
				toast.success("Booking cancelled");
				emit("cancelled");
			} catch (err) {
				throw new Error(errorMessage(err, "Couldn't cancel the booking. Please try again."));
			} finally {
				cancelling.value = false;
			}
		},
	});
}
</script>
