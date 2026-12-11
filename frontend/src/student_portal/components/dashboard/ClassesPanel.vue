<template>
	<!-- Today's classes only (Student Portal Settings > Today's Sessions Panel).
	     Shows up to LIMIT classes from the one running now / next; the rest are one click away
	     in the Timetable (or expand in place when the Timetable page is switched off). -->
	<SectionCard title="Today's Classes" icon="lucide-clock" :description="summary" fill>
		<template v-if="timetableOn" #actions>
			<Button variant="ghost" size="sm" icon-right="lucide-chevron-right" label="Timetable" :route="{ name: 'timetable' }" />
		</template>

		<EmptyState v-if="!rows.length" class="flex-1" compact icon="lucide-coffee" title="No classes today" description="Your timetable is clear for today." />

		<template v-else>
			<ul class="space-y-2">
				<li
					v-for="c in visible"
					:key="c.name"
					class="flex items-center gap-3 rounded-5 border px-3 py-2.5 transition-colors"
					:class="c.state === 'now' ? 'border-sp-accent bg-sp-accent-soft' : 'border-sp-border'"
				>
					<div class="w-[4.75rem] shrink-0 border-r border-sp-border pr-3" :class="c.state === 'done' ? 'opacity-60' : ''">
						<p class="text-sm-semibold tabular-nums text-ink-gray-9">{{ c.from_time || "—" }}</p>
						<p v-if="c.to_time" class="text-xs tabular-nums text-ink-gray-5">{{ c.to_time }}</p>
					</div>
					<div class="min-w-0 flex-1" :class="c.state === 'done' ? 'opacity-60' : ''">
						<p class="truncate text-sm-semibold text-ink-gray-9" :title="c.course_name">{{ c.course_name }}</p>
						<p class="flex flex-wrap gap-x-3 text-xs text-ink-gray-6">
							<span v-if="c.venue" class="inline-flex min-w-0 items-center gap-1"><span class="lucide-map-pin size-3 shrink-0" aria-hidden="true" /><span class="truncate">{{ c.venue }}</span></span>
							<span v-if="c.faculty" class="inline-flex min-w-0 items-center gap-1"><span class="lucide-user size-3 shrink-0" aria-hidden="true" /><span class="truncate">{{ c.faculty }}</span></span>
						</p>
					</div>
					<span v-if="c.state !== 'later'" class="shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold" :class="BADGE[c.state].cls">{{ BADGE[c.state].label }}</span>
				</li>
			</ul>

			<p v-if="allDone" class="mt-3 text-p-sm text-ink-gray-5">That's all for today.</p>

			<!-- mt-auto: sits at the bottom when the card is stretched to the calendar's height -->
			<div v-if="hidden > 0" class="mt-auto pt-3">
				<div class="border-t border-sp-border pt-2.5">
					<Button
						v-if="timetableOn"
						variant="ghost"
						size="sm"
						class="w-full"
						icon-right="lucide-arrow-right"
						:label="`View all ${rows.length} classes in Timetable`"
						:route="{ name: 'timetable' }"
					/>
					<Button
						v-else
						variant="ghost"
						size="sm"
						class="w-full"
						:icon-right="expanded ? 'lucide-chevron-up' : 'lucide-chevron-down'"
						:label="expanded ? 'Show less' : `Show ${hidden} more`"
						@click="expanded = !expanded"
					/>
				</div>
			</div>
		</template>
	</SectionCard>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from "vue";
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";

const props = defineProps({
	// [{ name, course_name, from_time, to_time, venue, faculty }], times as "9:00 AM", sorted by time
	today: { type: Array, default: () => [] },
	timetableOn: { type: Boolean, default: false },
});

const LIMIT = 3;
const BADGE = {
	now: { label: "Now", cls: "bg-sp-accent text-sp-on-accent" },
	next: { label: "Next", cls: "bg-sp-accent-soft text-sp-accent-strong" },
	done: { label: "Done", cls: "text-ink-gray-5" },
};

const expanded = ref(false);

// Re-evaluate Now / Next / Done every minute while the dashboard is open
const nowMin = ref(minutesNow());
const timer = setInterval(() => (nowMin.value = minutesNow()), 60_000);
onBeforeUnmount(() => clearInterval(timer));

function minutesNow() {
	const d = new Date();
	return d.getHours() * 60 + d.getMinutes();
}

// "9:00 AM" → 540; null when the time can't be read
function toMinutes(t) {
	const m = /^(\d{1,2}):(\d{2})\s*([AP]M)?$/i.exec((t || "").trim());
	if (!m) return null;
	let h = Number(m[1]) % 12;
	if (!m[3]) h = Number(m[1]);
	else if (m[3].toUpperCase() === "PM") h += 12;
	return h * 60 + Number(m[2]);
}

const rows = computed(() => {
	let nextGiven = false;
	return props.today.map((c) => {
		const from = toMinutes(c.from_time);
		const to = toMinutes(c.to_time) ?? (from != null ? from + 60 : null);
		let state = "later";
		if (from != null && to != null) {
			if (nowMin.value >= to) state = "done";
			else if (nowMin.value >= from) state = "now";
		}
		if (state === "later" && !nextGiven) {
			state = "next";
			nextGiven = true;
		}
		return { ...c, state };
	});
});

const allDone = computed(() => rows.value.length > 0 && rows.value.every((c) => c.state === "done"));

// Start at the class running now (or the next one); when the day is over, show the last ones
const start = computed(() => {
	const i = rows.value.findIndex((c) => c.state !== "done");
	return i === -1 ? Math.max(0, rows.value.length - LIMIT) : Math.min(i, Math.max(0, rows.value.length - LIMIT));
});

const visible = computed(() => (expanded.value ? rows.value : rows.value.slice(start.value, start.value + LIMIT)));
const hidden = computed(() => rows.value.length - Math.min(LIMIT, rows.value.length));

const summary = computed(() => {
	const n = rows.value.length;
	if (!n) return "";
	const left = rows.value.filter((c) => c.state !== "done").length;
	const label = `${n} class${n === 1 ? "" : "es"}`;
	return left === n || left === 0 ? label : `${label} · ${left} left`;
});
</script>
