// The application form, as the old portal and slcm/admission/clat/portal.py (_validate_submission).
// A field is [fieldname, label, type, options, required]. `required` is 1, or "parents" /
// "guardian": required by the answer to parents_unavailable (see utils/formRules.js isRequired).
import INDIA from "../../../../slcm/admission/clat/india_districts.json";

const YN = ["Yes", "No"];
export const OUTSIDE_INDIA = "Outside India";
/** States and union territories (slcm/admission/clat/india_districts.json, also the server's check). */
export const STATES = [...Object.keys(INDIA), OUTSIDE_INDIA];
/** The districts of a state, for the District dropdown (empty: not in India / no state yet). */
export const districtsOf = (state) => INDIA[state] || [];

/** LL.M. LLB result awaited: admitted provisionally on the Annexure-I declaration (2026-12-21). */
export const LLB_AWAITING = "Awaiting Result (Undertaking)";

// The round's marksheet deadline for declaration cases, as the admission notification writes it
const declarationDeadline = (s) =>
	s.round?.class_xii_deadline
		? new Date(`${s.round.class_xii_deadline}T00:00:00`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })
		: "the date notified by the University";

/** A note shown under a field (form and read-only view): text, or a function of the portal state. */
export const FIELD_HINTS = {
	date_of_birth: "As given in your CLAT admit card.",
	dob_on_class_x_marksheet: "If No, upload your Birth Certificate under Documents.",
	class_xii_status: (s) =>
		s.profile?.programme_level === "PG"
			? ""
			: `Candidates who are yet to write their Class XII Examination or have not received their marksheet are required to submit a Declaration to the effect that the Class XII Examination Marksheet shall be submitted on or before ${declarationDeadline(s)} and that the admission shall remain provisional until the submission of the certificate and the marksheet indicating that the candidate has met the eligibility criteria (see Annexure-I under Documents). Candidates who have written their Class XII examination in ${s.round?.clat_year ? s.round.clat_year - 1 : "the previous year"} or earlier must submit their Class XII Marksheet.`,
	llb_status: (s) =>
		`Candidates who are yet to receive their Degree Certificate or Marksheet shall submit a Declaration to the effect that the LLB Examination Marksheet and Certificate shall be submitted on or before ${declarationDeadline(s)}, and that admission will remain provisional until the submission of the certificate and the marksheet, indicating that the candidate has met the eligibility criteria (see Annexure-I under Documents).`,
	// BA LLB (2026-12-28, the Admissions Office's wording): housing fees go to a third-party vendor, so no
	// refund on withdrawal; LL.M. keeps the refund-if-not-allotted disclaimer
	hostel_required: (s) =>
		s.profile?.programme_level === "PG"
			? "The applicable accommodation fee must be paid along with the university fee. This amount will be refunded if the University is unable to allot accommodation."
			: "The applicable accommodation fee must be paid along with the university fee. Please note that as the housing fees go to a third-party vendor, it will not be refunded in case of withdrawal.",
};

/** Fields on a line of their own in the two-column form (each parent's "deceased?" question starts that parent's details). */
export const WIDE_FIELDS = new Set(["father_deceased", "mother_deceased"]);

/** The hint under a field, for this portal state ("" when none). */
export function fieldHint(name, state) {
	const hint = FIELD_HINTS[name];
	return (typeof hint === "function" ? hint(state || {}) : hint) || "";
}

/** LLM concentrations, ranked 1-4 (the CLAT Admission Candidate options; each at most once). */
export const CONCENTRATIONS = ["Public Law", "Law and Technology", "Commercial Law", "Criminal Law", "General Stream"];
export const CONCENTRATION_FIELDS = [1, 2, 3, 4].map((i) => `concentration_preference_${i}`);

/** Answers that decide the required documents: saved at once so the Documents list follows. */
export const DOC_DRIVERS = ["dob_on_class_x_marksheet", "class_xii_status", "llb_status", "llb_certificate_type"];

export function formSchema(profile) {
	const pg = profile.programme_level === "PG";
	return [
		{
			title: "Personal details",
			fields: [
				["gender", "Gender", "select", ["Male", "Female", "Transgender"], 1],
				["date_of_birth", "Date of birth", "date", null, 1],
				["dob_on_class_x_marksheet", "Is your date of birth mentioned on your Class X marks card?", "select", YN, 1],
				["mobile", "Mobile number", "text", null, 1],
				["alternate_mobile", "Alternate mobile number", "text"],
				["nationality", "Nationality", "text", null, 1],
				["religion", "Religion", "text"],
				["id_proof_type", "Government photo ID", "select",
					["Aadhaar Card", "Driving Licence", "Passport", "Voter ID", "Ration Card", "PAN Card (with photo)"], 1],
				["id_proof_number", "Photo ID number", "text", null, 1],
			],
		},
		{
			title: "Address",
			// BA LLB (2026-12-28, the Admissions Office's wording): University housing for every BA LLB
			// student; LL.M. keeps the Housing Fee / Bengaluru address note
			note: pg
				? "The Housing Fee is part of the University Fee only if you opt for accommodation. Candidates whose CLAT Admit Card shows a Bengaluru address are not given University accommodation."
				: "The university has arranged housing for all BA LLB (Hons) students in university accommodation across surrounding areas such as Rajarajeshwari Nagar and Pattanagere. All students of the BA LLB (Hons.) programmes are eligible to apply for this university accommodation and all outstation students will be allocated these residences at the time of registration.",
			fields: [
				["address", "Address", "textarea", null, 1],
				["city", "City", "text", null, 1],
				["state", "State", "combobox", STATES, 1],
				["district", "District", "district"],
				["pincode", "PIN code", "text", null, 1],
				["is_bengaluru_resident", "Does your CLAT Admit Card show a Bengaluru address?", "select", YN, 1],
				["hostel_required", "Do you want to opt for University arranged accommodation?", "select", YN, 1],
			],
		},
		{
			title: "Parents and guardian",
			note: `Give the name, mobile number and email of your father and mother.${pg ? " If a parent is deceased, choose Yes above their details: their mobile and email are then not needed." : ""} Only if the details of both parents are unavailable, choose Yes below and give your guardian's details instead.`,
			// LL.M. only (2026-12-21): a deceased parent's mobile and email are optional ("father" / "mother")
			fields: [
				pg ? ["father_deceased", "Is your father deceased?", "select", ["No", "Yes"]] : null,
				["father_name", "Father's name", "text", null, "parents"],
				["father_mobile", "Father's mobile", "text", null, "father"],
				["father_email", "Father's email", "email", null, "father"],
				["father_occupation", "Father's occupation", "text"],
				pg ? ["mother_deceased", "Is your mother deceased?", "select", ["No", "Yes"]] : null,
				["mother_name", "Mother's name", "text", null, "parents"],
				["mother_mobile", "Mother's mobile", "text", null, "mother"],
				["mother_email", "Mother's email", "email", null, "mother"],
				["mother_occupation", "Mother's occupation", "text"],
				["parents_unavailable", "Are the details of both your parents unavailable?", "select", ["No", "Yes"]],
				["guardian_name", "Guardian's name", "text", null, "guardian"],
				["guardian_mobile", "Guardian's mobile", "text", null, "guardian"],
				["guardian_email", "Guardian's email", "email", null, "guardian"],
			].filter(Boolean),
		},
		{
			title: "Education",
			fields: [
				["class_x_board", "Class X board", "text", null, 1],
				["class_x_year", "Class X year of passing", "number", null, 1],
				["class_x_percentage", "Class X %", "number"],
				["class_xii_status", "Class XII", "select", ["Passed", ...(pg ? [] : ["Appearing (Declaration)"])], 1],
				["class_xii_school", "Class XII school", "text"],
				["class_xii_city", "Class XII city", "text"],
				["class_xii_board", "Class XII board", "text"],
				["class_xii_year", "Class XII year of passing", "number"],
				["class_xii_percentage", "Class XII %", "number"],
			],
		},
		pg
			? {
					title: "Law degree (LL.B.)",
					note: `${profile.programme_name || "LL.M."} admission requires a law undergraduate degree. With a completed degree, upload the degree certificate (or the provisional degree certificate if it is not issued yet) with your transcript. Final-year students, and graduates who have not yet received the degree or provisional certificate, choose "${LLB_AWAITING}" and upload the signed Annexure-I undertaking instead.`,
					fields: [
						["llb_status", "LL.B. result", "select", ["Completed", LLB_AWAITING], 1],
						["llb_degree", "Law undergraduate degree", "select",
							["LL.B. (3-year)", "Integrated LL.B. (5-year, e.g. B.A., LL.B.)"], 1],
						["llb_college", "College", "text", null, 1],
						["llb_university", "University", "text", null, 1],
						["llb_city", "City", "text"],
						["llb_year", "Year of completion", "number", null, 1],
						["llb_percentage", "LLB % / CGPA", "number", null, "llb_completed"],
						["llb_certificate_type", "Which degree certificate will you upload?", "select",
							["Degree Certificate", "Provisional Degree Certificate"], "llb_completed"],
					],
				}
			: null,
		pg
			? {
					title: "LLM concentration preferences",
					note: "Rank four concentrations in your order of preference. Choose a different concentration for each preference.",
					// shown in purple under the section (form and read-only view)
					disclaimer: "Note: The allotment of concentrations will be made on the basis of a combination of your expressed preferences and your CLAT 2027 (PG) rank. The allotment is also subject to the completion of the admission process, including payment of fees, within the timelines that will be communicated to you separately.",
					fields: CONCENTRATION_FIELDS.map((f, i) => [f, `Preference ${i + 1}`, "select", CONCENTRATIONS, 1]),
				}
			: null,
	].filter(Boolean);
}

export const DECLARATIONS = [
	["decl_information_accurate", "I declare that all the information and documents provided are true and accurate. Any false information may lead to cancellation of my admission."],
	["decl_share_information", "I authorise the University to share my information with the CLAT Consortium and authorities as required."],
	["decl_receive_communications", "I agree to receive communications from the University on my email and mobile."],
	["decl_withdrawal_conditions", "I have read and agree to the withdrawal and refund conditions in the admission notification."],
];

/** Every form fieldname, for building the draft. */
export const allFields = (profile) => formSchema(profile).flatMap((s) => s.fields.map((f) => f[0]));
