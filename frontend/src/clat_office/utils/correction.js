// Where a correction request can start and when one is with the reviewer.
// Mirrors ALLOWED_FROM["request_documents"], LATE_CORRECTION_STAGES and in_correction_review() in
// clat_admission_candidate.py; the server checks again.
export const LATE_CORRECTION_STAGES = ["Provisionally Verified", "Provisionally Accepted", "Fee Pending", "Fee Paid", "Admission Confirmed"];
export const CORRECTION_STAGES = ["Form Sent", "Form Submitted", "Interview Scheduled", "Returned for Correction", ...LATE_CORRECTION_STAGES];

export const inCorrectionReview = (d) =>
	d.status === "Correction Review" || (LATE_CORRECTION_STAGES.includes(d.status) && d.document_verification_status === "Correction Review");
