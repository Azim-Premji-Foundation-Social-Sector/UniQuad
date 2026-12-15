<template>
	<!-- The term's sessions on frappe-ui's Calendar. A click opens a controlled
	     card (SessionDetails) positioned away from the Frappe sidebar; a right-click
	     opens the same actions as a menu. -->
	<ContextMenu :options="menuOptions">
		<div class="relative h-full">
			<div ref="area" class="h-full" @contextmenu="onContextMenu">
				<Calendar
					ref="calendar"
					:events="visibleEvents"
					:config="config"
					:on-click="onEventClick"
					@range-change="onRangeChange"
				/>
			</div>

			<Popover
				:open="popoverOpen"
				trigger="manual"
				:reference="popoverAnchor"
				:side="popoverSide"
				:align="popoverAlign"
				:offset="8"
				:collision-padding="popoverPadding"
				@update:open="onPopoverUpdate"
			>
				<template #trigger>
					<span class="sr-only" aria-hidden="true" />
				</template>
				<template #default>
					<SessionDetails
						v-if="selectedSession"
						:session="selectedSession"
						:can="can"
						@action="(type) => run(type, selectedSession)"
						@close="closePopover"
					/>
					<div v-else-if="selectedEvent" class="w-72 max-w-[calc(100vw-24px)] p-4 text-p-sm">
						<div class="flex items-start justify-between gap-2">
							<div class="min-w-0">
								<Badge label="Institutional Calendar" theme="pink" variant="subtle" size="sm" />
								<div class="mt-2 text-base-semibold text-ink-gray-9">{{ selectedEvent.title }}</div>
							</div>
							<Button
								variant="ghost"
								size="sm"
								icon="lucide-x"
								aria-label="Close event details"
								title="Close"
								@click="closePopover"
							/>
						</div>
						<div class="mt-2 text-ink-gray-6">No classes are scheduled on this day.</div>
					</div>
				</template>
			</Popover>
		</div>
	</ContextMenu>
</template>

<script setup>
import { computed, nextTick, onUnmounted, ref, watch } from "vue";
import { Badge, Button, ContextMenu, Popover } from "frappe-ui";
import { Calendar, CalendarActiveEvent } from "frappe-ui/experimental";
import SessionDetails from "./SessionDetails.vue";
import { sessionActions } from "../sessions.js";

const props = defineProps({
	events: { type: Array, required: true },
	sessions: { type: Map, required: true }, // name -> session
	can: { type: Object, required: true },
});
const emit = defineEmits(["action"]);

const config = {
	defaultMode: "Week",
	isEditMode: false,
	scrollToHour: 8,
	hourHeight: 56,
	weekends: ["sunday"],
};

const calendar = ref(null);
const area = ref(null);
const target = ref(null); // the session that was right-clicked
const visibleRange = ref(null);

function onRangeChange(range) {
	visibleRange.value = range;
}

// Only hand the calendar events that intersect its visible window; passing
// thousands of term-wide sessions at once triggers expensive deep-watching and
// per-day overlap layout across every day in the term.
const visibleEvents = computed(() => {
	const range = visibleRange.value;
	if (!range?.startDate || !range?.endDate) return [];
	const { startDate, endDate } = range;
	return props.events.filter((ev) => ev.toDate >= startDate && ev.fromDate <= endDate);
});

const popoverOpen = ref(false);
const selectedEvent = ref(null);
const popoverAnchor = ref(null);
const popoverSide = ref("right");
const popoverAlign = ref("center");
const popoverPadding = ref({ top: 12, right: 12, bottom: 12, left: 12 });

let probingContextMenu = false;
let lastClosed = { id: null, at: 0 };

const sessionOf = (calendarEvent) => props.sessions.get(calendarEvent?.id) || null;
const selectedSession = computed(() => sessionOf(selectedEvent.value));

function closePopover() {
	popoverOpen.value = false;
	selectedEvent.value = null;
	popoverAnchor.value = null;
}

function onPopoverUpdate(value) {
	if (!value) {
		lastClosed = { id: selectedEvent.value?.id ?? null, at: performance.now() };
		popoverOpen.value = false;
	}
}

function computePlacement(pill) {
	const areaRect = area.value?.getBoundingClientRect();
	const pillRect = pill.getBoundingClientRect();
	const cardWidth = 352;
	const cardHeight = 300;
	// Keep popovers inside the main calendar area so they never clip behind Frappe's left sidebar.
	const leftBound = Math.max(12, Math.round((areaRect?.left ?? 0) + 8));
	popoverPadding.value = { top: 12, right: 12, bottom: 12, left: leftBound };

	if (!areaRect) {
		popoverSide.value = "bottom";
		popoverAlign.value = "center";
		return;
	}

	const rightRoom = areaRect.right - pillRect.right;
	const leftRoom = pillRect.left - areaRect.left;
	const bottomRoom = window.innerHeight - pillRect.bottom;

	if (areaRect.width < 540 || (rightRoom < cardWidth && leftRoom < cardWidth)) {
		popoverSide.value = bottomRoom < cardHeight && pillRect.top > cardHeight ? "top" : "bottom";
		popoverAlign.value = "center";
	} else if (rightRoom >= cardWidth || rightRoom >= leftRoom) {
		popoverSide.value = "right";
		popoverAlign.value = "center";
	} else {
		popoverSide.value = "left";
		popoverAlign.value = "center";
	}
}

function onEventClick({ e, calendarEvent }) {
	if (probingContextMenu || !calendarEvent) return;

	if (popoverOpen.value && selectedEvent.value?.id === calendarEvent.id) {
		closePopover();
		return;
	}
	if (!popoverOpen.value && lastClosed.id === calendarEvent.id && performance.now() - lastClosed.at < 250) {
		lastClosed = { id: null, at: 0 };
		return;
	}

	const pill = e?.currentTarget instanceof Element ? e.currentTarget : e?.target?.closest?.(".event");
	if (!pill) return;

	computePlacement(pill);
	selectedEvent.value = calendarEvent;
	popoverAnchor.value = pill;
	popoverOpen.value = false;
	nextTick(() => {
		if (selectedEvent.value?.id === calendarEvent.id) {
			popoverOpen.value = true;
		}
	});
}

function run(type, session) {
	closePopover();
	emit("action", { type, session });
}

/**
 * Which session was right-clicked. The calendar's pills carry no id in the
 * DOM, but a click on one marks it active (CalendarActiveEvent): click it
 * while probingContextMenu is set to read the id without opening the card.
 * Off a session, the browser's own menu is left alone.
 */
function onContextMenu(e) {
	closePopover();
	const pill = e.target.closest?.(".event");
	let session = null;
	if (pill && area.value?.contains(pill)) {
		probingContextMenu = true;
		try {
			pill.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
			session = props.sessions.get(CalendarActiveEvent.value) || null;
		} finally {
			probingContextMenu = false;
		}
	}
	if (!session) {
		e.stopPropagation();
		return;
	}
	target.value = session;
}

const menuOptions = computed(() => {
	const s = target.value;
	if (!s) return [];
	const can = sessionActions(s, props.can);
	const item = (type, label, icon, extra = {}) => ({
		label,
		icon,
		disabled: !can[type].enabled,
		description: can[type].reason || undefined,
		onClick: () => run(type, s),
		...extra,
	});
	return [
		{
			group: "Actions",
			options: [
				item("edit", "Edit", "lucide-pencil"),
				item("swap", "Swap Session", "lucide-arrow-left-right"),
				item("cancel", "Cancel", "lucide-calendar-x"),
			],
		},
		{ group: "Danger", options: [item("remove", "Delete", "lucide-trash-2", { theme: "red" })] },
	];
});

watch(() => props.events, closePopover);

onUnmounted(closePopover);

defineExpose({
	/** Show this date (today when omitted). */
	goTo: (date) => {
		closePopover();
		calendar.value?.setCalendarDate(date);
	},
	closePopover,
});
</script>
