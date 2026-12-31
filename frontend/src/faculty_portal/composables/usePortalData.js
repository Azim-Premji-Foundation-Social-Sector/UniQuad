// Read data for the shell pages (Announcements, My Courses, Venue Booking, Profile).
// useCall must run during setup: each function is called from a page's <script setup>.
import { useCall } from "frappe-ui";
import { facultyPortalApi } from "../services/facultyPortal";

const get = (url, params) => useCall({ url, method: "GET", params });

export const useAnnouncements = () => get(facultyPortalApi.urls.announcements);
export const useMyCourses = () => get(facultyPortalApi.urls.myCourses);
export const useVenueBookings = () => get(facultyPortalApi.urls.venueBookings);
export const useVenueTypes = () => get(facultyPortalApi.urls.venueTypes);
export const useProfile = () => get(facultyPortalApi.urls.profile);
