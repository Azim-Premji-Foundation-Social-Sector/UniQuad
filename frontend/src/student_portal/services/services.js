// Services area endpoints: Hostel Management, Venue Booking, Placements
// (slcm.api.student_portal_services), plus the student venue methods the old page used
// (slcm.api.student_portal.*) and the Venue Booking DocType's room search. Reads GET, writes POST.
import { useCall } from "frappe-ui";
import { getMethod, method, postMethod } from "./api";

const S = "slcm.api.student_portal_services.";
const SP = "slcm.api.student_portal.";
const VENUE_QUERY = "slcm.slcm.doctype.venue_booking.venue_booking.get_venue_query";

export const servicesApi = {
	// reads (call during setup)
	hostel: () => useCall({ url: method(S + "get_hostel") }),
	venueBookings: () => useCall({ url: method(S + "get_venue_bookings") }),
	placement: () => useCall({ url: method(S + "get_placement") }),

	// imperative
	// Venues of a type, big enough, open to the student's roles and free for the time (as the old page)
	venueOptions: (filters) =>
		getMethod(VENUE_QUERY, { doctype: "Venue Booking", txt: "", searchfield: "name", start: 0, page_len: 100, filters: JSON.stringify(filters) }),
	submitVenueBooking: (args) => postMethod(SP + "submit_venue_booking", args),
	cancelVenueBooking: (name) => postMethod(SP + "cancel_venue_booking", { booking_name: name }),
	updateVenueAttachment: (name, url) => postMethod(SP + "update_venue_booking_attachment", { booking_name: name, attachment: url }),
	applyForOpportunity: (opportunity) => postMethod(S + "apply_for_opportunity", { opportunity }),
	uploadPrivateFile,
};

/** Upload one file as a private File the student owns; resolves with its file_url. */
async function uploadPrivateFile(file) {
	const body = new FormData();
	body.append("file", file, file.name);
	body.append("is_private", "1");
	let res;
	try {
		res = await fetch("/api/method/upload_file", {
			method: "POST",
			credentials: "same-origin",
			headers: { Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
			body,
		});
	} catch {
		throw new Error("Network error during file upload. Check your connection and try again.");
	}
	const json = await res.json().catch(() => ({}));
	const url = json?.message?.file_url;
	if (!res.ok || !url) throw new Error("File upload failed. Please try a smaller file or a different format.");
	return url;
}
