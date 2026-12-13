// The Faculty Portal's backend endpoints (shell, announcements, courses, venue booking, profile,
// settings). Pages reach them through composables; the Attendance, Grades and Dashboard areas have
// their own service files. Reads are GET (useCall / getMethod), writes POST.
import { getMethod, method, postMethod } from "./api";

const M = "slcm.api.faculty_portal";

export const facultyPortalApi = {
	// imperative (outside setup)
	boot: () => getMethod(`${M}.get_boot`),
	notifications: () => getMethod(`${M}.get_faculty_notifications`),
	logout: () => postMethod("logout"),

	// useCall urls
	urls: {
		announcements: method(`${M}.get_announcements`),
		myCourses: method(`${M}.get_my_courses`),
		classStudents: method(`${M}.get_class_students`),
		venueBookings: method(`${M}.get_my_venue_bookings`),
		venueTypes: method(`${M}.get_venue_types`),
		profile: method(`${M}.get_profile`),
	},

	// GET helpers for event handlers
	classStudents: (className) => getMethod(`${M}.get_class_students`, { class_name: className }),
	venueOptions: (filters) =>
		getMethod("slcm.slcm.doctype.venue_booking.venue_booking.get_venue_query", {
			doctype: "Venue Booking",
			txt: "",
			searchfield: "name",
			start: 0,
			page_len: 100,
			filters: JSON.stringify(filters),
		}),

	// writes
	createVenueBooking: (args) => postMethod(`${M}.create_venue_booking`, args),
	cancelVenueBooking: (name) => postMethod(`${M}.cancel_my_venue_booking`, { name }),
	updateProfile: (args) => postMethod(`${M}.update_profile`, args),
	changePassword: (oldPassword, newPassword) =>
		postMethod(`${M}.change_password`, { old_password: oldPassword, new_password: newPassword }),
	savePreferences: (prefs) => postMethod(`${M}.save_preferences`, prefs),
	// Frappe's standard reset: emails a link to the account's address
	requestPasswordReset: (email) => postMethod("frappe.core.doctype.user.user.reset_password", { user: email }),
};
