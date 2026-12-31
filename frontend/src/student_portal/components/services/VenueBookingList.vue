<template>
	<!-- Booking history: a table from 1024px, one card per booking below. Actions: view the
	     attachment, upload / replace it and cancel (both while Pending Allotment). -->
	<div>
		<div class="hidden lg:block sp-scroll-x">
			<table class="w-full text-left text-sm">
				<thead class="bg-surface-gray-1 text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">
					<tr>
						<th class="px-4 py-2.5">Ref #</th>
						<th class="px-3 py-2.5">Event / Purpose</th>
						<th class="px-3 py-2.5">Venue</th>
						<th class="px-3 py-2.5">Date & Time</th>
						<th class="px-3 py-2.5 text-right">Attendees</th>
						<th class="px-3 py-2.5">Status</th>
						<th class="px-4 py-2.5 text-right">Actions</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="b in rows" :key="b.name" class="border-t border-sp-border align-top">
						<td class="whitespace-nowrap px-4 py-3 text-xs text-ink-gray-6">{{ b.name }}</td>
						<td class="max-w-[260px] px-3 py-3">
							<div class="break-words font-medium text-ink-gray-9">{{ b.event_name }}</div>
							<div v-if="b.reason" class="mt-0.5 break-words text-xs text-ink-gray-5">{{ short(b.reason) }}</div>
							<div v-if="b.admin_remarks" class="mt-1 flex items-start gap-1 text-xs" :class="remarkTone(b)">
								<span :class="[remarkIcon(b), 'mt-px size-3.5 shrink-0']" aria-hidden="true" /><span class="break-words">{{ short(b.admin_remarks) }}</span>
							</div>
						</td>
						<td class="px-3 py-3 text-ink-gray-7">
							<div>{{ b.venue_name }}</div>
							<div class="text-xs text-ink-gray-5">{{ b.venue_type }}<template v-if="b.capacity"> · cap. {{ b.capacity }}</template></div>
						</td>
						<td class="whitespace-nowrap px-3 py-3 text-ink-gray-7">{{ b.start.label }}<br /><span class="text-xs text-ink-gray-5">to {{ b.end.label }}</span></td>
						<td class="px-3 py-3 text-right tabular-nums">{{ b.attendees || "—" }}</td>
						<td class="px-3 py-3"><StatusBadge :status="b.status" :label="b.status_label" /></td>
						<td class="whitespace-nowrap px-4 py-2.5 text-right"><VenueBookingActions :booking="b" :busy="busy" @attach="$emit('attach', b)" @cancel="$emit('cancel', b)" /></td>
					</tr>
				</tbody>
			</table>
		</div>
		<ul class="divide-y divide-sp-border lg:hidden">
			<li v-for="b in rows" :key="b.name" class="space-y-1.5 px-4 py-3">
				<div class="flex items-start justify-between gap-2">
					<span class="min-w-0 break-words text-sm-semibold text-ink-gray-9">{{ b.event_name }}</span>
					<StatusBadge :status="b.status" :label="b.status_label" />
				</div>
				<div class="flex items-center gap-1.5 text-xs text-ink-gray-6">
					<span class="lucide-map-pin size-3.5 shrink-0" aria-hidden="true" />
					<span class="min-w-0 break-words">{{ b.venue_name }} · {{ b.venue_type }}<template v-if="b.attendees"> · {{ b.attendees }} attendees</template></span>
				</div>
				<div class="flex items-center gap-1.5 text-xs text-ink-gray-6"><span class="lucide-clock size-3.5 shrink-0" aria-hidden="true" />{{ b.start.label }} – {{ b.end.label }}</div>
				<p v-if="b.reason" class="break-words text-xs text-ink-gray-5">{{ short(b.reason) }}</p>
				<p v-if="b.admin_remarks" class="flex items-start gap-1 text-xs" :class="remarkTone(b)">
					<span :class="[remarkIcon(b), 'mt-px size-3.5 shrink-0']" aria-hidden="true" /><span class="break-words">{{ b.admin_remarks }}</span>
				</p>
				<div class="flex items-center justify-between gap-2 pt-0.5">
					<span class="text-xs text-ink-gray-4 tabular-nums">{{ b.name }}</span>
					<VenueBookingActions :booking="b" :busy="busy" @attach="$emit('attach', b)" @cancel="$emit('cancel', b)" />
				</div>
			</li>
		</ul>
	</div>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import VenueBookingActions from "./VenueBookingActions.vue";

defineProps({
	rows: { type: Array, required: true }, // get_venue_bookings().bookings
	busy: { type: String, default: "" }, // booking being changed
});
defineEmits(["attach", "cancel"]);

const short = (text) => (text.length > 80 ? text.slice(0, 80) + "…" : text);
const remarkTone = (b) => (b.status === "Allotted" ? "text-sp-success" : b.status === "Rejected" ? "text-sp-danger" : "text-sp-info");
const remarkIcon = (b) => (b.status === "Allotted" ? "lucide-circle-check" : b.status === "Rejected" ? "lucide-circle-x" : "lucide-info");
</script>
