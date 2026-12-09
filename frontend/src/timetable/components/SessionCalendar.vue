<template>
	<!-- The term's sessions on frappe-ui's Calendar. A click opens a session's
	     card (SessionDetails); a right-click opens the same actions as a menu. -->
	<ContextMenu :options="menuOptions">
		<div class="h-full">
			<div ref="area" class="h-full" @contextmenu="onContextMenu">
				<Calendar ref="calendar" :events="events" :config="config">
					<template #event-popover-content="{ calendarEvent, close }">
						<SessionDetails
							v-if="sessionOf(calendarEvent)"
							:session="sessionOf(calendarEvent)"
							:can="can"
							@action="(type) => run(type, sessionOf(calendarEvent), close)"
						/>
						<div v-else class="w-64 p-4 text-p-sm">
							<div class="text-base-semibold text-ink-gray-9">{{ calendarEvent.title }}</div>
							<div class="mt-1 text-ink-gray-6">Institutional Calendar · no classes are scheduled on this day.</div>
						</div>
					</template>
				</Calendar>
			</div>
		</div>
	</ContextMenu>
</template>

<script setup>
import { computed, ref } from "vue";
import { ContextMenu } from "frappe-ui";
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

const sessionOf = (calendarEvent) => props.sessions.get(calendarEvent?.id) || null;

function run(type, session, close) {
	close?.();
	emit("action", { type, session });
}

/**
 * Which session was right-clicked. The calendar's pills carry no id in the
 * DOM, but a click on one marks it active (CalendarActiveEvent): click it
 * once to read the id and once more to close the card that click opened.
 * Off a session, the browser's own menu is left alone.
 */
function onContextMenu(e) {
	const pill = e.target.closest?.(".event");
	let session = null;
	if (pill && area.value?.contains(pill)) {
		const click = () => pill.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
		click();
		session = props.sessions.get(CalendarActiveEvent.value) || null;
		click();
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

defineExpose({
	/** Show this date (today when omitted). */
	goTo: (date) => calendar.value?.setCalendarDate(date),
});
</script>
