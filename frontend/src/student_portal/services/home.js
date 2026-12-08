// Home area endpoints: Dashboard, Announcements, Timetable, Profile, Documents
// (slcm.api.student_portal_home), plus the existing student-checked methods these pages used
// before (calendar, bank details, passbook, downloads in slcm.api.student_portal; Google Calendar
// sync in slcm.slcm.doctype.time_table.google_calendar_sync). Reads are GET, writes POST.
import { useCall } from "frappe-ui";
import { fileUrl, getMethod, method, postMethod } from "./api";

const H = "slcm.api.student_portal_home.";
const SP = "slcm.api.student_portal.";
const GCAL = "slcm.slcm.doctype.time_table.google_calendar_sync.";

export const homeApi = {
	// reads (call during setup)
	dashboard: () => useCall({ url: method(H + "get_dashboard") }),
	announcements: () => useCall({ url: method(H + "get_announcements") }),
	timetable: () => useCall({ url: method(H + "get_timetable") }),
	profile: () => useCall({ url: method(H + "get_profile") }),
	documents: () => useCall({ url: method(H + "get_documents") }),

	// imperative
	calendar: (start, end, className) => getMethod(SP + "get_student_calendar", { start, end, class_name: className || undefined }),
	syncCalendar: (email) => postMethod(GCAL + "sync_student_calendar", { email }),
	addGuardian: (values) => postMethod(H + "add_guardian", values),
	submitBankDetails: (values) => postMethod(SP + "submit_bank_details", values),
	uploadPassbook: (kind, fileUrl) => postMethod(SP + "upload_bank_passbook", { kind, file_url: fileUrl }),
	uploadPrivateFile,
};

// Download links (open in a new tab; each method checks the record is the student's own)
export const homeFiles = {
	recordPdf: (doctype, name) => fileUrl(SP + "download_student_record_pdf", { doctype, name }),
	studentMasterDocument: (fieldname) => fileUrl(SP + "download_student_master_document", { fieldname }),
};

/** Upload a private file (Frappe's upload_file), resolving with its file_url. */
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
		throw new Error("Upload failed. Check your internet connection and try again.");
	}
	const json = await res.json().catch(() => ({}));
	const url = json?.message?.file_url;
	if (!res.ok || !url) throw new Error("Upload failed. Please try again.");
	return url;
}
