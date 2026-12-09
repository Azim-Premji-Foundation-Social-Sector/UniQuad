<template>
	<!-- Hostel Management: the student's accommodation, hall leader, warden, the office's remarks and
	     their complaints. Read-only, as the old page. -->
	<div class="space-y-4">
		<PageHeader title="Hostel" description="Your accommodation and who to contact." />
		<PageSkeleton v-if="page.loading && !data" :blocks="['hero', 'grid2']" what="hostel details" />
		<LoadError v-else-if="page.error && !data" what="your hostel details" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<div v-if="!data.is_hosteller" class="sp-card">
				<EmptyState
					icon="lucide-bed-double"
					title="No Hostel Allocation"
					description="No active hostel allocation found for your account. If you are a resident student, please contact the Hostel Office."
				/>
			</div>

			<template v-else>
				<!-- My accommodation -->
				<section class="sp-card sp-card-pad border-l-4 !border-l-sp-accent" aria-labelledby="hs-hostel">
					<div class="flex flex-wrap items-start justify-between gap-4">
						<div class="min-w-0">
							<div class="text-2xs font-semibold uppercase tracking-wider text-ink-gray-5">My Accommodation</div>
							<h2 id="hs-hostel" class="mt-1 break-words text-xl-semibold text-ink-gray-9">{{ data.hostel.name || "—" }}</h2>
							<div v-if="chips.length" class="mt-2 flex flex-wrap gap-1.5">
								<span v-for="c in chips" :key="c.text" class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 px-2.5 py-1 text-xs text-ink-gray-7">
									<span :class="[c.icon, 'size-3.5 text-sp-accent']" aria-hidden="true" />{{ c.text }}
								</span>
							</div>
						</div>
						<div class="flex flex-col items-start gap-1.5 sm:items-end sm:text-right">
							<StatusBadge :status="residentStatus" :label="residentLabel" size="md" />
							<span v-if="data.tenure" class="text-xs text-ink-gray-5">Resident for {{ data.tenure }}</span>
							<span v-if="endsSoon" class="text-xs font-medium text-sp-warning">
								Allocation ends in {{ plural(data.days_to_end, "day") }}
							</span>
						</div>
					</div>

					<dl class="mt-4 grid grid-cols-2 gap-4 border-t border-sp-border pt-4 sm:grid-cols-3 xl:grid-cols-5">
						<div v-for="f in facts" :key="f.label" class="flex min-w-0 items-start gap-2.5">
							<span class="flex size-9 shrink-0 items-center justify-center rounded-full bg-sp-accent-soft text-sp-accent" aria-hidden="true">
								<span :class="[f.icon, 'size-[18px]']" />
							</span>
							<div class="min-w-0">
								<dt class="text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">{{ f.label }}</dt>
								<dd class="mt-0.5 truncate" :class="f.value ? 'text-base-medium text-ink-gray-9' : 'text-sm text-ink-gray-5'" :title="f.value">
									{{ f.value || f.empty }}
								</dd>
								<dd v-if="f.sub" class="text-xs text-ink-gray-5">{{ f.sub }}</dd>
							</div>
						</div>
					</dl>
				</section>

				<div class="grid gap-4 lg:grid-cols-2">
					<HostelContactCard
						title="Your Hall Leader"
						icon="lucide-users"
						role="Hall Leader"
						:hostel="data.hostel.name"
						:person="data.hall_leader"
						no-contact="Contact details aren't listed yet. Reach your hall leader through the Hostel Office."
						none="No hall leader is listed for your hostel yet. Contact the Hostel Office for help."
					/>
					<HostelContactCard
						title="Your Warden"
						icon="lucide-user-cog"
						role="Warden"
						:hostel="data.hostel.name"
						:person="data.warden"
						no-contact="Contact details aren't listed yet. Reach your warden through the Hostel Office or the Helpdesk."
						none="No warden is assigned to your hostel yet. Contact the Hostel Office for help."
					/>
				</div>

				<div v-if="data.allocation.remarks" class="sp-card flex items-start gap-2.5 border-sp-info px-4 py-3 text-sm text-ink-gray-8" role="note">
					<span class="lucide-info mt-0.5 size-4 shrink-0 text-sp-info" aria-hidden="true" />
					<span class="whitespace-pre-line break-words">{{ data.allocation.remarks }}</span>
				</div>

				<HostelComplaints v-if="data.complaints.length" :complaints="data.complaints" :open="data.open_complaints" />
			</template>
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import HostelContactCard from "../components/services/HostelContactCard.vue";
import HostelComplaints from "../components/services/HostelComplaints.vue";
import { servicesApi } from "../services/services";
import { formatDate, plural } from "../utils/format";

const page = servicesApi.hostel();
const data = computed(() => page.data);

const chips = computed(() => {
	const h = data.value?.hostel || {};
	return [
		h.code && { icon: "lucide-hash", text: h.code },
		h.type && { icon: "lucide-users", text: `${h.type} hostel` },
		h.block && { icon: "lucide-building-2", text: `Block ${h.block}` },
	].filter(Boolean);
});

// The allocation's own status when the office set one (e.g. "Vacated"), else "Active Resident"
const allocStatus = computed(() => data.value?.allocation?.status || "");
const residentStatus = computed(() => (!allocStatus.value || /^active/i.test(allocStatus.value) ? "Active" : allocStatus.value));
const residentLabel = computed(() => (residentStatus.value === "Active" ? "Active Resident" : allocStatus.value));
const endsSoon = computed(() => {
	const d = data.value?.days_to_end;
	return d !== null && d !== undefined && d >= 0 && d <= 30;
});

const facts = computed(() => {
	const d = data.value;
	const a = d.allocation;
	return [
		{ label: "Room", icon: "lucide-door-closed", value: d.room.number, empty: "—", sub: d.room.floor ? `Floor ${d.room.floor}` : "" },
		{ label: "Bed", icon: "lucide-bed-single", value: d.bed, empty: "Not assigned yet" },
		{
			label: "Key No.",
			icon: "lucide-key-round",
			value: d.key_number,
			empty: "Not issued",
			sub: d.key_number ? (d.keys_handed_over ? "Handed over" : "Not collected yet") : "",
		},
		{ label: "Allotted Since", icon: "lucide-calendar-check", value: a.from_date ? formatDate(a.from_date) : "", empty: "—", sub: a.status },
		{ label: "Allocation Until", icon: "lucide-calendar-range", value: a.to_date ? formatDate(a.to_date) : "", empty: "Ongoing" },
	];
});
</script>
