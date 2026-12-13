<template>
	<!-- From 1024px a table (Admin remarks from 1280px); below, one card per booking. -->
	<div>
		<div class="hidden lg:block fp-scroll-x">
			<table class="w-full text-left text-sm">
				<thead class="bg-surface-gray-1 text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">
					<tr>
						<th class="px-4 py-2.5">Event / purpose</th>
						<th class="px-3 py-2.5">Venue</th>
						<th class="px-3 py-2.5">Date & time</th>
						<th class="px-3 py-2.5 text-right">Attendees</th>
						<th class="px-3 py-2.5">Status</th>
						<th class="hidden px-3 py-2.5 xl:table-cell">Admin remarks</th>
						<th class="px-4 py-2.5"><span class="sr-only">View</span></th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="b in rows" :key="b.name" class="cursor-pointer border-t border-fp-border hover:bg-surface-gray-1" @click="$emit('open', b)">
						<td class="max-w-[180px] px-4 py-2.5 xl:max-w-[220px]"><div class="truncate font-medium text-ink-gray-9" :title="b.event_name">{{ b.event_name }}</div><div class="text-xs text-ink-gray-5">{{ b.venue_type }}</div></td>
						<td class="px-3 py-2.5 text-ink-gray-7">{{ b.venue_name }}</td>
						<td class="whitespace-nowrap px-3 py-2.5 text-ink-gray-7">{{ b.start_fmt }}<br /><span class="text-xs text-ink-gray-5">to {{ b.end_fmt }}</span></td>
						<td class="px-3 py-2.5 text-right tabular-nums">{{ b.attendees }}</td>
						<td class="px-3 py-2.5"><StatusBadge :status="b.status" :label="b.status_label" /></td>
						<td class="hidden max-w-[200px] px-3 py-2.5 xl:table-cell"><div class="truncate text-ink-gray-6" :title="b.admin_remarks">{{ b.admin_remarks || "—" }}</div></td>
						<td class="px-4 py-2.5 text-right"><Button size="sm" variant="ghost" icon="lucide-eye" :aria-label="`View ${b.event_name}`" @click.stop="$emit('open', b)" /></td>
					</tr>
				</tbody>
			</table>
		</div>
		<ul class="divide-y divide-[var(--fp-border)] lg:hidden">
			<li v-for="b in rows" :key="b.name">
				<button type="button" class="w-full space-y-1.5 px-4 py-3 text-left hover:bg-surface-gray-1" @click="$emit('open', b)">
					<div class="flex items-start justify-between gap-2">
						<span class="min-w-0 text-sm-semibold text-ink-gray-9">{{ b.event_name }}</span>
						<StatusBadge :status="b.status" :label="b.status_label" />
					</div>
					<div class="flex items-center gap-1.5 text-xs text-ink-gray-6"><span class="lucide-door-open size-3.5" aria-hidden="true" />{{ b.venue_name }} · {{ b.attendees }} attendees</div>
					<div class="flex items-center gap-1.5 text-xs text-ink-gray-6"><span class="lucide-clock size-3.5" aria-hidden="true" />{{ b.start_fmt }} – {{ b.end_fmt }}</div>
					<p v-if="b.admin_remarks" class="line-clamp-2 text-xs text-ink-gray-5">{{ b.admin_remarks }}</p>
				</button>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";

defineProps({
	rows: { type: Array, required: true }, // get_my_venue_bookings().bookings
});
defineEmits(["open"]);
</script>
