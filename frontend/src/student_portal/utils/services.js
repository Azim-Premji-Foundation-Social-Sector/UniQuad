// Pure helpers for the Services area (Venue Booking attachments).

// The old venue form: PDF, image or Word document, at most 10 MB
export const ATTACHMENT_ACCEPT = ".pdf,.jpg,.jpeg,.png,.doc,.docx";
const ALLOWED = ATTACHMENT_ACCEPT.split(",");
export const ATTACHMENT_MAX_MB = 10;

/** A message when `file` can't be attached, else "". */
export function checkAttachment(file) {
	const name = String(file?.name || "").toLowerCase();
	if (!ALLOWED.some((ext) => name.endsWith(ext))) return "Please attach a PDF, image (JPG / PNG) or Word document.";
	if (file.size > ATTACHMENT_MAX_MB * 1024 * 1024) return `File too large. Maximum size is ${ATTACHMENT_MAX_MB} MB.`;
	return "";
}
