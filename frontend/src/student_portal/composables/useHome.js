// Home area page data (Dashboard, Announcements, Timetable, Profile, Documents): each returns the
// page's useCall resource ({ data, loading, error, reload }). Call during setup.
import { homeApi } from "../services/home";

export const useDashboard = () => homeApi.dashboard();
export const useAnnouncements = () => homeApi.announcements();
export const useTimetable = () => homeApi.timetable();
export const useProfile = () => homeApi.profile();
export const useDocuments = () => homeApi.documents();
