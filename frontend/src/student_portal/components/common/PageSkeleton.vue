<template>
	<!-- First-load placeholder shaped like the page it stands in for, so nothing jumps when the data
	     arrives. `blocks` lists the page's sections top to bottom, each "type" or "type-count":
	       hero / hero-lg   summary card (lg: with avatar, e.g. Profile)
	       kpi-N            N stat tiles in a row (2–4)
	       tabs             a row of tab pills
	       toolbar          a filter / search bar card
	       table-N          card with a header and N table rows
	       list-N           card with a header and N list rows
	       calendar         month calendar card
	       cards-N          grid of N cards (e.g. courses)
	       grid2            two list cards side by side
	       form-N           card with N label + field pairs and a button
	       steps-N          N process steps in a row
	     Shells use the portal's own .sp-card, so Corner Style, card colour and dark mode apply. -->
	<div class="space-y-4" role="status" aria-live="polite" aria-busy="true">
		<span class="sr-only">Loading{{ what ? ` ${what}` : "" }}…</span>
		<template v-for="(b, i) in parsed" :key="i">
			<div v-if="b.type === 'hero'" class="sp-card flex items-center gap-4 p-4 sm:p-5" :class="b.lg ? 'min-h-[138px]' : 'min-h-[90px]'" aria-hidden="true">
				<Skeleton v-if="b.lg" class="size-16 shrink-0 rounded-full" />
				<div class="min-w-0 flex-1 space-y-2.5">
					<Skeleton class="h-5 w-2/5 max-w-xs rounded-3" />
					<Skeleton class="h-3.5 w-3/5 max-w-md rounded-3" />
					<Skeleton v-if="b.lg" class="h-3.5 w-1/3 max-w-[12rem] rounded-3" />
				</div>
				<Skeleton class="hidden h-9 w-28 shrink-0 rounded-5 sm:block" />
			</div>

			<div v-else-if="b.type === 'kpi'" class="grid gap-3" :class="KPI_COLS[b.n] || KPI_COLS[4]" aria-hidden="true">
				<div v-for="k in b.n" :key="k" class="sp-card space-y-3 p-4">
					<div class="flex items-center justify-between gap-2">
						<Skeleton class="h-3 w-1/2 rounded-3" />
						<Skeleton class="size-8 rounded-4" />
					</div>
					<Skeleton class="h-6 w-1/3 rounded-3" />
					<Skeleton class="h-3 w-2/3 rounded-3" />
				</div>
			</div>

			<div v-else-if="b.type === 'tabs'" class="flex gap-2" aria-hidden="true">
				<Skeleton v-for="k in 3" :key="k" class="h-8 w-24 rounded-5" />
			</div>

			<div v-else-if="b.type === 'toolbar'" class="sp-card flex flex-wrap items-center gap-2 p-3" aria-hidden="true">
				<Skeleton class="h-9 min-w-0 flex-[1_1_240px] rounded-4" />
				<Skeleton class="h-9 w-40 rounded-4" />
			</div>

			<div v-else-if="b.type === 'table'" class="sp-card overflow-hidden" aria-hidden="true">
				<CardHead />
				<div class="hidden gap-4 border-b border-sp-border bg-surface-gray-1 px-5 py-2.5 sm:grid sm:grid-cols-[2fr_1fr_1fr_1fr]">
					<Skeleton v-for="c in 4" :key="c" class="h-3 w-2/3 rounded-3" />
				</div>
				<div v-for="r in b.n" :key="r" class="grid grid-cols-2 gap-x-4 gap-y-2 border-b border-sp-border px-4 py-3.5 last:border-b-0 sm:grid-cols-[2fr_1fr_1fr_1fr] sm:px-5">
					<Skeleton class="col-span-2 h-4 w-3/4 rounded-3 sm:col-span-1" />
					<Skeleton v-for="c in 3" :key="c" class="h-4 rounded-3" :class="c === 3 ? 'hidden w-1/2 sm:block' : 'w-2/3'" />
				</div>
			</div>

			<div v-else-if="b.type === 'list'" class="sp-card overflow-hidden" aria-hidden="true">
				<CardHead />
				<ListRows :n="b.n" />
			</div>

			<div v-else-if="b.type === 'calendar'" class="sp-card overflow-hidden" aria-hidden="true">
				<div class="flex items-center justify-between gap-3 border-b border-sp-border px-4 py-3.5 sm:px-5">
					<Skeleton class="h-5 w-40 rounded-3" />
					<div class="flex items-center gap-2">
						<Skeleton class="size-8 rounded-4" />
						<Skeleton class="h-5 w-28 rounded-3" />
						<Skeleton class="size-8 rounded-4" />
					</div>
				</div>
				<div class="grid grid-cols-7 gap-1.5 p-3 sm:gap-2 sm:p-4">
					<Skeleton v-for="d in 7" :key="`h${d}`" class="mx-auto mb-1 h-3 w-6 rounded-3" />
					<Skeleton v-for="d in 35" :key="d" class="h-12 rounded-4 sm:h-16" />
				</div>
			</div>

			<div v-else-if="b.type === 'cards'" class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-hidden="true">
				<div v-for="k in b.n" :key="k" class="sp-card space-y-3 p-4 sm:p-5">
					<div class="flex items-start gap-3">
						<Skeleton class="size-10 shrink-0 rounded-5" />
						<div class="min-w-0 flex-1 space-y-2">
							<Skeleton class="h-4 w-4/5 rounded-3" />
							<Skeleton class="h-3 w-1/2 rounded-3" />
						</div>
					</div>
					<Skeleton class="h-3 w-full rounded-3" />
					<Skeleton class="h-2 w-full rounded-full" />
				</div>
			</div>

			<div v-else-if="b.type === 'grid2'" class="grid gap-4 lg:grid-cols-2" aria-hidden="true">
				<div v-for="k in 2" :key="k" class="sp-card overflow-hidden">
					<CardHead />
					<ListRows :n="4" />
				</div>
			</div>

			<div v-else-if="b.type === 'form'" class="sp-card overflow-hidden" aria-hidden="true">
				<CardHead />
				<div class="grid gap-4 p-4 sm:grid-cols-2 sm:p-5">
					<div v-for="k in b.n" :key="k" class="space-y-2">
						<Skeleton class="h-3 w-1/3 rounded-3" />
						<Skeleton class="h-9 w-full rounded-4" />
					</div>
				</div>
				<div class="flex justify-end border-t border-sp-border px-4 py-3 sm:px-5">
					<Skeleton class="h-9 w-32 rounded-5" />
				</div>
			</div>

			<div v-else-if="b.type === 'steps'" class="grid gap-3 sm:grid-cols-3" aria-hidden="true">
				<div v-for="k in b.n" :key="k" class="sp-card flex items-center gap-3 p-4">
					<Skeleton class="size-8 shrink-0 rounded-full" />
					<div class="min-w-0 flex-1 space-y-2">
						<Skeleton class="h-3.5 w-2/3 rounded-3" />
						<Skeleton class="h-3 w-1/2 rounded-3" />
					</div>
				</div>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, defineComponent, h } from "vue";
import { Skeleton } from "frappe-ui";

const props = defineProps({
	// Sections of the page, top to bottom (see the comment above). Default: the old generic layout.
	blocks: { type: Array, default: () => ["hero", "kpi-4", "grid2"] },
	// For screen readers: "Loading <what>…"
	what: { type: String, default: "" },
});

const TYPES = ["hero", "kpi", "tabs", "toolbar", "table", "list", "calendar", "cards", "grid2", "form", "steps"];
const DEFAULT_N = { kpi: 4, table: 5, list: 4, cards: 6, form: 4, steps: 3 };
const KPI_COLS = { 2: "sm:grid-cols-2", 3: "sm:grid-cols-3", 4: "grid-cols-2 lg:grid-cols-4" };

// "kpi-4" → { type: "kpi", n: 4 }; "hero-lg" → { type: "hero", lg: true }. Unknown types are skipped,
// counts are kept between 1 and 12 so a typo can't draw hundreds of rows.
const parsed = computed(() =>
	props.blocks
		.map((spec) => {
			const [type, arg] = String(spec).split("-");
			if (!TYPES.includes(type)) return null;
			const n = Math.min(Math.max(parseInt(arg, 10) || DEFAULT_N[type] || 1, 1), 12);
			return { type, n, lg: arg === "lg" };
		})
		.filter(Boolean),
);

// Card header: title + subtitle, as SectionCard
const CardHead = defineComponent({
	render: () =>
		h("div", { class: "space-y-2 border-b border-sp-border px-4 py-3.5 sm:px-5" }, [
			h(Skeleton, { class: "h-4 w-40 max-w-[60%] rounded-3" }),
			h(Skeleton, { class: "h-3 w-56 max-w-[80%] rounded-3" }),
		]),
});

// List rows: icon, two lines, a right-hand value
const ListRows = defineComponent({
	props: { n: { type: Number, default: 4 } },
	setup: (p) => () =>
		Array.from({ length: p.n }, (_, i) =>
			h("div", { key: i, class: "flex items-center gap-3 border-b border-sp-border px-4 py-3 last:border-b-0 sm:px-5" }, [
				h(Skeleton, { class: "size-8 shrink-0 rounded-full" }),
				h("div", { class: "min-w-0 flex-1 space-y-2" }, [
					h(Skeleton, { class: "h-3.5 w-3/5 rounded-3" }),
					h(Skeleton, { class: "h-3 w-2/5 rounded-3" }),
				]),
				h(Skeleton, { class: "hidden h-5 w-16 shrink-0 rounded-full sm:block" }),
			]),
		),
});
</script>
