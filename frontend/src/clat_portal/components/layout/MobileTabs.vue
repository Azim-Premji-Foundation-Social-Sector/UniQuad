<template>
	<!-- Phones / tablets: the main steps as a bottom tab bar, as in the Student, Faculty and Parent
	     portals; "More" opens every step in a sheet from the bottom. Hidden from 1024px, where the
	     sidebar lists the steps. -->
	<nav class="clat-tabbar fixed inset-x-0 bottom-0 z-30 border-t border-outline-gray-2 bg-surface-base lg:hidden" aria-label="Admission steps">
		<div class="grid" :style="{ gridTemplateColumns: `repeat(${items.length + 1}, minmax(0, 1fr))` }">
			<RouterLink
				v-for="t in items"
				:key="t.key"
				:to="tabRoute(t.key)"
				class="relative flex h-14 min-w-0 flex-col items-center justify-center gap-0.5 px-1 text-[11px] font-medium"
				:class="active(t) ? 'text-clat-accent' : 'text-ink-gray-5'"
				:aria-current="active(t) ? 'page' : undefined"
			>
				<span v-if="active(t)" class="absolute inset-x-5 top-0 h-0.5 rounded-full bg-clat-accent" aria-hidden="true" />
				<span class="relative">
					<span :class="[t.icon, 'block size-5']" aria-hidden="true" />
					<span v-if="t.attention" class="absolute -right-1 -top-0.5 size-2 rounded-full bg-amber-500 ring-2 ring-white" aria-hidden="true" />
				</span>
				<span class="max-w-full truncate">{{ SHORT[t.key] || t.label }}</span>
				<span v-if="t.attention" class="sr-only">(needs your attention)</span>
			</RouterLink>
			<button
				ref="trigger"
				type="button"
				class="relative flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium"
				:class="moreActive ? 'text-clat-accent' : 'text-ink-gray-5'"
				aria-haspopup="dialog"
				:aria-expanded="open"
				@click="open = true"
			>
				<span v-if="moreActive" class="absolute inset-x-5 top-0 h-0.5 rounded-full bg-clat-accent" aria-hidden="true" />
				<span class="relative">
					<span class="lucide-ellipsis block size-5" aria-hidden="true" />
					<span v-if="moreAttention" class="absolute -right-1 -top-0.5 size-2 rounded-full bg-amber-500 ring-2 ring-white" aria-hidden="true" />
				</span>
				More
			</button>
		</div>
	</nav>

	<Teleport to="body">
		<Transition name="clat-fade">
			<div v-if="open" class="fixed inset-0 z-50 bg-black/40" aria-hidden="true" @click="close" />
		</Transition>
		<!-- dragged away: the sheet already slid out from the finger, so no second leave animation -->
		<Transition name="clat-sheet" :css="!dragClosed" @after-enter="focusCurrent" @after-leave="dragClosed = false">
			<div
				v-if="open"
				ref="sheet"
				role="dialog"
				aria-modal="true"
				aria-labelledby="clat-steps-title"
				class="clat-sheet fixed inset-x-0 bottom-0 z-50 mx-auto flex max-h-[85dvh] max-w-xl flex-col rounded-t-[20px] bg-surface-base shadow-2xl"
				@keydown.esc="close"
			>
				<!-- the grabber and the title row: drag down to dismiss (follows the finger, a flick closes it) -->
				<div
					class="clat-sheet-handle"
					@pointerdown="dragStart"
					@pointermove="dragMove"
					@pointerup="dragEnd"
					@pointercancel="dragEnd"
				>
				<div class="flex justify-center pt-2" aria-hidden="true"><span class="h-1 w-10 rounded-full bg-surface-gray-4" /></div>
				<div class="flex items-center justify-between px-5 pb-2 pt-3">
					<h2 id="clat-steps-title" class="clat-serif text-lg-semibold text-ink-gray-9">Admission steps</h2>
					<button type="button" class="clat-press grid size-9 place-items-center rounded-full text-ink-gray-6 active:bg-surface-gray-2" aria-label="Close" @click="close">
						<span class="lucide-x size-5" aria-hidden="true" />
					</button>
				</div>
				</div>
				<ul class="clat-sheet-list overflow-y-auto overscroll-contain px-3 pb-3">
					<li v-for="(t, i) in tabs" :key="t.key">
						<div v-if="i === steps.length && i < tabs.length" class="mx-2 my-2 border-t border-outline-gray-1" aria-hidden="true" />
						<RouterLink
							:to="tabRoute(t.key)"
							class="clat-press flex min-h-12 items-center gap-3 rounded-6 px-3 py-2.5 text-base"
							:class="active(t) ? 'bg-clat-accent-soft text-clat-accent' : 'text-ink-gray-8 active:bg-surface-gray-2'"
							:aria-current="active(t) ? 'page' : undefined"
							@click="close"
						>
							<span :class="[t.icon, 'size-5 shrink-0']" aria-hidden="true" />
							<span class="flex-1" :class="active(t) ? 'font-semibold' : ''">{{ t.label }}</span>
							<span
								v-if="t.badge"
								class="rounded-full px-2 py-0.5 text-xs-medium tabular-nums"
								:class="t.attention ? 'bg-surface-amber-2 text-ink-amber-7' : 'bg-surface-gray-2 text-ink-gray-6'"
							>{{ t.badge }}</span>
							<span v-if="active(t)" class="lucide-check size-4 shrink-0" aria-hidden="true" />
						</RouterLink>
					</li>
				</ul>
			</div>
		</Transition>
	</Teleport>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useTabs } from "../../composables/useTabs";
import { portal } from "../../stores/portal";

// not steps of the admission: kept below a line in the sheet
const EXTRA = new Set(["requests", "helpdesk"]);
// labels that fit a tab (the sheet and the desktop list keep the full ones)
const SHORT = { form: "Form", submit: "Submit", xii: "Class XII", requests: "Requests", helpdesk: "Help" };
// which four steps get a tab: while the application is open, the steps to finish it; after that,
// what comes next (interview, fee, reporting ...). The rest are under More.
const EDITING = ["overview", "form", "documents", "submit"];
const LATER = ["overview", "interview", "fee", "reporting", "xii", "undertakings", "helpdesk", "documents", "form"];

const route = useRoute();
const { tabs: allTabs, tabRoute } = useTabs();
const open = ref(false);
const trigger = ref(null);
const sheet = ref(null);

const steps = computed(() => allTabs.value.filter((t) => !EXTRA.has(t.key)));
// the steps first, then Change requests / Helpdesk
const tabs = computed(() => [...steps.value, ...allTabs.value.filter((t) => EXTRA.has(t.key))]);
const active = (t) => route.name === t.key;
const items = computed(() => {
	const byKey = Object.fromEntries(allTabs.value.map((t) => [t.key, t]));
	const order = portal.state?.editable ? EDITING : LATER;
	return order.map((k) => byKey[k]).filter(Boolean).slice(0, 4);
});
const shown = computed(() => new Set(items.value.map((t) => t.key)));
// a step that has no tab of its own is open: More is the tab you are on
const moreActive = computed(() => !items.value.some(active));
const moreAttention = computed(() => tabs.value.some((t) => t.attention && !shown.value.has(t.key)));

function close() {
	open.value = false;
}

// ---- drag to dismiss (Apple's fluid-interface rules: 1:1 tracking from where it was grabbed, soft
// resistance upward, momentum projected at release, the slide out continues from the finger)
const dragClosed = ref(false);
let drag = null; // { id, startY, dy, history: [{ y, t }] }
const EASE = "transform 280ms cubic-bezier(0.32, 0.72, 0, 1)"; // critically damped feel, no overshoot
const reduceMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function setY(y, animate) {
	const el = sheet.value;
	if (!el) return;
	el.style.transition = animate ? EASE : "none";
	el.style.transform = y ? `translateY(${y}px)` : "";
}
// past the top edge the sheet follows less and less (a hard stop reads as frozen)
function rubberband(over, size, c = 0.55) {
	return (over * size * c) / (size + c * Math.abs(over));
}
// where a flick would come to rest (Apple's projection, scroll-like deceleration)
function project(velocity, rate = 0.998) {
	return ((velocity / 1000) * rate) / (1 - rate);
}
function dragStart(e) {
	if (e.button !== 0 || e.target.closest("button")) return; // the close button stays a button
	e.currentTarget.setPointerCapture(e.pointerId);
	drag = { id: e.pointerId, startY: e.clientY, dy: 0, history: [{ y: e.clientY, t: e.timeStamp }] };
}
function dragMove(e) {
	if (!drag || e.pointerId !== drag.id) return;
	const raw = e.clientY - drag.startY;
	drag.dy = raw < 0 ? rubberband(raw, sheet.value?.offsetHeight || 400) : raw;
	drag.history = [...drag.history.slice(-4), { y: e.clientY, t: e.timeStamp }];
	setY(drag.dy, false);
}
function dragEnd(e) {
	if (!drag || e.pointerId !== drag.id) return;
	const { dy, history } = drag;
	drag = null;
	// the finger's speed as it let go: only the last ~100 ms of movement count, so a pause before
	// release is no flick
	const recent = [...history, { y: e.clientY, t: e.timeStamp }].filter((h) => e.timeStamp - h.t <= 100);
	const first = recent[0];
	const last = recent[recent.length - 1];
	const velocity = recent.length > 1 && last.t > first.t ? ((last.y - first.y) / (last.t - first.t)) * 1000 : 0; // px/s
	const height = sheet.value?.offsetHeight || 400;
	if (dy > 0 && dy + project(velocity) > height * 0.4) {
		// out the way it came in, from where the finger let go
		if (reduceMotion()) return close();
		dragClosed.value = true;
		setY(height + 24, true);
		sheet.value?.addEventListener("transitionend", close, { once: true });
		setTimeout(close, 400); // in case transitionend does not fire
	} else {
		setY(0, true); // back home
	}
}
function focusCurrent() {
	(sheet.value?.querySelector("[aria-current=page]") || sheet.value?.querySelector("a,button"))?.focus();
}
// while the sheet is open the page behind it does not scroll; closing gives focus back to More
watch(open, async (isOpen) => {
	document.documentElement.style.overflow = isOpen ? "hidden" : "";
	if (!isOpen) {
		await nextTick();
		trigger.value?.focus({ preventScroll: true });
	}
});
// a step opened another way (Next / Back) closes the sheet
watch(() => route.name, close);
onBeforeUnmount(() => {
	document.documentElement.style.overflow = "";
});
</script>
