// The new venue booking form: fields, the free-room list, client checks and submit.
// Rooms come from the Venue Booking DocType's get_venue_query: the chosen type, big enough, open to
// the student's roles and free at the chosen time (as the old page). The server checks all of that
// again on submit (slcm.api.student_portal.submit_venue_booking) and refuses overlaps and past times.
// Times are the device's clock ("YYYY-MM-DDTHH:MM" from datetime-local), sent as "YYYY-MM-DD HH:MM:00".
import { computed, reactive, ref, watch } from "vue";
import { servicesApi } from "../services/services";
import { errorMessage } from "../utils/notify";
import { checkAttachment } from "../utils/services";

const pad = (n) => String(n).padStart(2, "0");
const local = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
const plusMinutes = (value, m) => local(new Date(new Date(value).getTime() + m * 60000));
const sqlTime = (v) => (v ? v.replace("T", " ") + ":00" : "");

// The next half hour: the old form started at "now", which was already past on submit
function nextSlot() {
	const d = new Date();
	d.setSeconds(0, 0);
	d.setMinutes(d.getMinutes() < 30 ? 30 : 60);
	return local(d);
}

export function useVenueBookingForm({ onCreated } = {}) {
	const blank = () => {
		const start = nextSlot();
		return { venue_type: "", attendees: "", start, end: plusMinutes(start, 30), room: "", event_name: "", reason: "", file: null };
	};
	const form = reactive(blank());
	const errors = reactive({});
	const serverError = ref("");
	const saving = ref("");
	const minStart = ref(local(new Date()));

	// Moving the start keeps the chosen length (at least 30 minutes)
	watch(
		() => form.start,
		(start, old) => {
			if (!start) return;
			const length = old && form.end ? new Date(form.end) - new Date(old) : 30 * 60000;
			form.end = plusMinutes(start, Math.max(30, Math.round(length / 60000)));
		},
	);

	const duration = computed(() => {
		if (!form.start || !form.end) return "";
		const mins = Math.round((new Date(form.end) - new Date(form.start)) / 60000);
		if (!(mins > 0)) return "";
		const h = Math.floor(mins / 60);
		const m = mins % 60;
		return [h ? `${h} hr${h > 1 ? "s" : ""}` : "", m ? `${m} min` : ""].filter(Boolean).join(" ");
	});

	// Free rooms, refreshed as type / size / time change (latest reply wins)
	const rooms = reactive({ list: [], loading: false, error: "" });
	let seq = 0;
	let timer = null;
	watch(
		() => [form.venue_type, form.attendees, form.start, form.end],
		() => {
			clearTimeout(timer);
			timer = setTimeout(loadRooms, 300);
		},
	);
	async function loadRooms() {
		const mine = ++seq;
		if (!form.venue_type || !(Number(form.attendees) > 0)) {
			Object.assign(rooms, { list: [], loading: false, error: "" });
			form.room = "";
			return;
		}
		rooms.loading = true;
		const filters = { venue_type: form.venue_type, expected_attendees: Number(form.attendees), include_booked: 0, sort_order: "asc" };
		if (form.start && form.end && form.start < form.end) {
			filters.start_datetime = sqlTime(form.start);
			filters.end_datetime = sqlTime(form.end);
		}
		try {
			const list = await servicesApi.venueOptions(filters);
			if (mine !== seq) return;
			Object.assign(rooms, { list: (list || []).filter((r) => !r.is_booked), error: "" });
			if (!rooms.list.some((r) => r.value === form.room)) form.room = "";
		} catch (err) {
			if (mine === seq) Object.assign(rooms, { list: [], error: errorMessage(err, "Error loading rooms.") });
		} finally {
			if (mine === seq) rooms.loading = false;
		}
	}
	const roomOptions = computed(() => [
		{ label: rooms.list.length ? "Select room" : "Select venue type and attendees first", value: "" },
		...rooms.list.map((r) => ({ label: `${r.description || r.value} (cap: ${r.capacity})`, value: r.value })),
	]);
	const roomCapacity = computed(() => rooms.list.find((r) => r.value === form.room)?.capacity || 0);
	const roomHint = computed(() => {
		if (rooms.loading) return { icon: "lucide-loader-circle animate-spin", text: "Checking availability…", tone: "text-ink-gray-5" };
		if (rooms.error) return { icon: "lucide-circle-alert", text: rooms.error, tone: "text-sp-danger" };
		if (!form.venue_type || !(Number(form.attendees) > 0)) return { icon: "lucide-info", text: "Choose the venue type and attendees to see the free rooms.", tone: "text-ink-gray-5" };
		if (!rooms.list.length) return { icon: "lucide-circle-x", text: "No room of this type is free for that time and size. Try another time or type.", tone: "text-sp-danger" };
		if (form.room) return { icon: "lucide-circle-check", text: `Venue is available for booking. Capacity: ${roomCapacity.value}`, tone: "text-sp-success" };
		return { icon: "lucide-info", text: `${rooms.list.length} room${rooms.list.length === 1 ? "" : "s"} free for that time.`, tone: "text-ink-gray-5" };
	});

	function setFile(file) {
		errors.file = "";
		if (file) {
			const problem = checkAttachment(file);
			if (problem) {
				errors.file = problem;
				form.file = null;
				return false;
			}
		}
		form.file = file || null;
		return true;
	}

	function validate() {
		for (const k of Object.keys(errors)) delete errors[k];
		if (!form.venue_type) errors.venue_type = "Please select a Venue Type.";
		if (!(Number(form.attendees) >= 1)) errors.attendees = "Expected Attendees must be at least 1.";
		if (!form.start) errors.start = "Please select a Start Date & Time.";
		else if (new Date(form.start) < new Date()) errors.start = "Start Date & Time cannot be in the past.";
		if (!form.end) errors.end = "Please select an End Date & Time.";
		else if (form.start && form.end <= form.start) errors.end = "End Date & Time must be after Start Date & Time.";
		if (!form.room) errors.room = "Please select a Room.";
		if (!form.event_name.trim()) errors.event_name = "Please enter an Event / Purpose.";
		if (form.reason.length > 500) errors.reason = "Description can be at most 500 characters.";
		return !Object.keys(errors).length;
	}

	function reset() {
		Object.assign(form, blank());
		for (const k of Object.keys(errors)) delete errors[k];
		serverError.value = "";
		minStart.value = local(new Date());
	}

	async function submit() {
		serverError.value = "";
		if (!validate()) return null;
		try {
			let attachment = "";
			if (form.file) {
				saving.value = "Uploading…";
				attachment = await servicesApi.uploadPrivateFile(form.file);
			}
			saving.value = "Submitting…";
			const res = await servicesApi.submitVenueBooking({
				event_name: form.event_name.trim(),
				venue_type: form.venue_type,
				room: form.room,
				start_datetime: sqlTime(form.start),
				end_datetime: sqlTime(form.end),
				expected_attendees: Number(form.attendees),
				reason: form.reason.trim(),
				attachment,
			});
			reset();
			onCreated?.(res?.name);
			return res?.name || "";
		} catch (err) {
			serverError.value = errorMessage(err, "Couldn't submit the booking. Please try again.");
			return null;
		} finally {
			saving.value = "";
		}
	}

	return { form, errors, serverError, saving, minStart, duration, rooms, roomOptions, roomHint, setFile, submit, reset };
}
