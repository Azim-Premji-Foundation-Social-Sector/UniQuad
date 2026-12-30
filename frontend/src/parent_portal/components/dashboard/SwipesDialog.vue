<template>
	<!-- Every RFID entry / exit swipe of the ward (dashboard > Entry / exit > View all): a date range,
	     swipes grouped by day in aligned columns, 50 at a time. Only the list scrolls. -->
	<Dialog :open="open" :size="wide ? '4xl' : '2xl'" @update:open="(v) => !v && $emit('close')">
		<template #title>
			<div class="min-w-0">
				<h2 class="text-xl-semibold text-ink-gray-9">Entry / exit history</h2>
				<p class="mt-0.5 truncate text-sm text-ink-gray-6">
					{{ session.ward?.full_name || "Your ward" }}
					<template v-if="state.loaded"> · {{ plural(state.total, "swipe") }}{{ rangeLabel }}</template>
				</p>
			</div>
		</template>

		<div class="flex flex-col gap-3">
			<form class="grid grid-cols-2 items-end gap-2 sm:grid-cols-[1fr_1fr_auto]" role="search" @submit.prevent="apply">
				<label class="flex min-w-0 flex-col gap-1 text-xs font-medium text-ink-gray-6">
					From
					<TextInput v-model="from" type="date" :max="to || undefined" aria-label="From date" />
				</label>
				<label class="flex min-w-0 flex-col gap-1 text-xs font-medium text-ink-gray-6">
					To
					<TextInput v-model="to" type="date" :min="from || undefined" aria-label="To date" />
				</label>
				<div class="col-span-2 flex gap-1.5 sm:col-span-1">
					<Button type="submit" variant="solid" class="pp-btn-brand flex-1 sm:flex-none" label="Apply" :disabled="!dirty" />
					<Button icon="lucide-rotate-ccw" aria-label="Show all dates" tooltip="Show all dates" :disabled="!hasRange" @click="reset" />
				</div>
			</form>

			<div class="overflow-hidden rounded-5 border border-pp-border">
				<!-- First load -->
				<div v-if="!state.loaded && !state.error" class="space-y-2 p-3" aria-busy="true" aria-label="Loading swipes">
					<Skeleton v-for="i in 6" :key="i" class="h-11 w-full rounded-4" />
				</div>
				<LoadError v-else-if="state.error && !state.items.length" compact what="entry and exit records" :error="state.error" :loading="state.loading" @retry="reload" />
				<EmptyState
					v-else-if="!state.items.length"
					compact
					icon="lucide-contact-round"
					title="No swipes"
					:description="hasRange ? 'No entry or exit swipes in this period.' : 'Gate swipes will appear here once recorded.'"
				/>

				<div v-else class="max-h-[min(60vh,560px)] overflow-y-auto overscroll-contain [&>section:last-child_li:last-child]:border-b-0" :class="state.loading ? 'opacity-60' : ''" tabindex="0" aria-label="Entry and exit swipes">
					<!-- Column headings (tablet and up); a column with nothing in it is left out -->
					<div class="sticky top-0 z-[2] hidden h-9 items-center gap-4 border-b border-pp-border bg-pp-card px-4 text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-5 md:grid" :style="grid" aria-hidden="true">
						<span>Time</span>
						<span>Gate</span>
						<span v-if="cols.location">Location</span>
						<span v-if="cols.device">Device</span>
						<span v-if="cols.course">Class</span>
						<span v-if="cols.source" class="text-right">Source</span>
					</div>

					<section v-for="g in groups" :key="g.date" :aria-label="g.date">
						<h3 class="sticky top-0 z-[1] flex items-center justify-between border-b border-pp-border bg-surface-gray-2 px-4 py-2 text-sm-semibold text-ink-gray-9 md:top-9">
							<span>{{ g.day ? `${g.day}, ` : "" }}{{ g.date }}</span>
							<span class="text-xs font-medium text-ink-gray-5">{{ plural(g.items.length, "swipe") }}</span>
						</h3>
						<ul>
							<li
								v-for="lg in g.items"
								:key="lg.id"
								class="flex items-start gap-3 border-b border-pp-border px-4 py-2.5 text-sm md:grid md:items-center md:gap-4"
								:style="grid"
							>
								<span class="w-[6.5rem] shrink-0 font-semibold tabular-nums text-ink-gray-9 md:w-auto">{{ lg.clock }}</span>
								<!-- Phone: the details stack under the gate -->
								<div class="min-w-0 flex-1 md:contents">
									<span class="block truncate text-ink-gray-8" :title="lg.place">{{ lg.place || "—" }}</span>
									<span v-if="cols.location" class="block truncate text-ink-gray-6 max-md:text-xs" :title="lg.location">
										<span class="md:hidden" aria-hidden="true">Location: </span>{{ lg.location || dash }}
									</span>
									<span v-if="cols.device" class="block truncate tabular-nums text-ink-gray-6 max-md:text-xs">
										<span class="md:hidden" aria-hidden="true">Device </span>{{ lg.device || dash }}
									</span>
									<span v-if="cols.course" class="block truncate text-ink-gray-6 max-md:text-xs" :title="lg.course">{{ lg.course || dash }}</span>
								</div>
								<span v-if="cols.source" class="shrink-0 md:text-right">
									<span v-if="lg.source" class="inline-block rounded-full border border-pp-border px-2 py-0.5 text-xs font-semibold text-ink-gray-6">{{ lg.source }}</span>
								</span>
							</li>
						</ul>
					</section>
				</div>
			</div>
		</div>

		<template #actions>
			<div class="flex w-full flex-wrap items-center justify-between gap-2">
				<p class="text-sm text-ink-gray-6" aria-live="polite">
					<template v-if="state.loaded">Showing <strong class="text-ink-gray-9">{{ state.items.length }}</strong> of {{ state.total }}</template>
					<span v-if="state.error && state.items.length" class="ml-2 text-pp-danger" role="alert">Couldn't load more.</span>
				</p>
				<div class="flex gap-1.5">
					<Button v-if="state.hasMore || (state.error && state.items.length)" :label="state.error ? 'Retry' : 'Load more'" icon-left="lucide-chevrons-down" :loading="state.loading" @click="more" />
					<Button label="Close" @click="$emit('close')" />
				</div>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, Dialog, Skeleton, TextInput } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import { useSwipes } from "../../composables/useSwipes";
import { session } from "../../stores/session";
import { formatDate, plural } from "../../utils/format";

const props = defineProps({ open: { type: Boolean, default: false } });
defineEmits(["close"]);

const { state, reload, more, setRange, open: load } = useSwipes({ lazy: true });
watch(() => props.open, (v) => v && load(), { immediate: true });

const dash = "—";
const from = ref("");
const to = ref("");
const dirty = computed(() => from.value !== state.fromDate || to.value !== state.toDate);
const hasRange = computed(() => !!(from.value || to.value || state.fromDate || state.toDate));
const rangeLabel = computed(() => {
	const f = state.fromDate, t = state.toDate;
	if (!f && !t) return "";
	if (f && t) return f === t ? ` on ${formatDate(f)}` : ` from ${formatDate(f)} to ${formatDate(t)}`;
	return f ? ` from ${formatDate(f)}` : ` up to ${formatDate(t)}`;
});

function apply() {
	if (dirty.value) setRange(from.value, to.value);
}
function reset() {
	from.value = to.value = "";
	setRange("", "");
}

// Swipes come newest first; consecutive ones on the same day form a group
const groups = computed(() => {
	const out = [];
	for (const lg of state.items) {
		const last = out[out.length - 1];
		if (last && last.date === lg.date) last.items.push(lg);
		else out.push({ date: lg.date, day: lg.day, items: [lg] });
	}
	return out;
});

// Only columns that have a value somewhere, so the table has no empty gaps
const cols = computed(() => ({
	location: state.items.some((x) => x.location),
	device: state.items.some((x) => x.device),
	course: state.items.some((x) => x.course),
	source: state.items.some((x) => x.source),
}));
// Few columns (gate, device, source): a narrower dialog, so the columns sit together
const wide = computed(() => cols.value.location || cols.value.course);
const grid = computed(() => {
	const c = ["7.5rem", "minmax(0,1fr)"];
	if (cols.value.location) c.push("minmax(0,1fr)");
	if (cols.value.device) c.push("6rem");
	if (cols.value.course) c.push("minmax(0,1.3fr)");
	if (cols.value.source) c.push("5rem");
	return { "--cols": c.join(" "), gridTemplateColumns: "var(--cols)" };
});
</script>
