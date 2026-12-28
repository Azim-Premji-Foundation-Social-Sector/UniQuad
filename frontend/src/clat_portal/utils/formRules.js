// Field formats and the submit check: the same rules as slcm/admission/clat/form_rules.py and
// portal.py _validate_submission (the server checks them again). They read the draft object.
import { CONCENTRATION_FIELDS, DECLARATIONS, formSchema, LLB_AWAITING } from "../config/schema";

const THIS_YEAR = new Date().getFullYear();
const str = (v) => String(v ?? "").trim();

const mobile = {
	inputmode: "numeric", maxlength: 13, keep: /[^\d+ ]/g,
	check: (v) => {
		let d = v.replace(/\D/g, "");
		if (d.length === 12 && d.startsWith("91")) d = d.slice(2);
		else if (d.length === 11 && d.startsWith("0")) d = d.slice(1);
		return /^[6-9]\d{9}$/.test(d) ? "" : "Enter a 10-digit mobile number starting with 6, 7, 8 or 9";
	},
};
const name = { maxlength: 100, check: (v) => (/^[A-Za-z][A-Za-z .'-]{0,99}$/.test(v) ? "" : "Use letters only (spaces, . ' and - are allowed)") };
const email = { inputmode: "email", maxlength: 140, check: (v) => (/^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(v) ? "" : "Enter a valid email address") };
const yearUpTo = (last) => ({
	inputmode: "numeric", maxlength: 4, keep: /\D/g,
	check: (v) => (/^\d{4}$/.test(v) && +v >= 1950 && +v <= last ? "" : `Enter a 4-digit year, not later than ${last}`),
});
const year = yearUpTo(THIS_YEAR);
// Class XII may be next year's: candidates still in Class XII apply ("Appearing")
const xiiYear = yearUpTo(THIS_YEAR + 1);
const percent = { inputmode: "decimal", check: (v) => (!isNaN(v) && +v >= 0 && +v <= 100 ? "" : "Enter a number from 0 to 100") };

export const ID_RULES = {
	"Aadhaar Card": [/^[2-9]\d{11}$/, "12 digits, not starting with 0 or 1", 12, true],
	"PAN Card (with photo)": [/^[A-Z]{5}\d{4}[A-Z]$/, "like ABCDE1234F", 10],
	Passport: [/^[A-Z]\d{7}$/, "one letter and 7 digits, like A1234567", 8],
	"Voter ID": [/^[A-Z]{3}\d{7}$/, "3 letters and 7 digits, like ABC1234567", 10],
	"Driving Licence": [/^[A-Z0-9]{10,16}$/, "10 to 16 letters and digits", 16],
	"Ration Card": [/^[A-Z0-9]{6,20}$/, "6 to 20 letters and digits", 20],
};

// check(value, draft) -> message or ""
export const FIELD_RULES = {
	pincode: { inputmode: "numeric", maxlength: 6, keep: /\D/g, check: (v) => (/^[1-9]\d{5}$/.test(v) ? "" : "Enter the 6-digit PIN code") },
	mobile, father_mobile: mobile, mother_mobile: mobile, guardian_mobile: mobile,
	alternate_mobile: {
		...mobile,
		check: (v, d) => mobile.check(v)
			|| (v.replace(/\D/g, "").slice(-10) === str(d.mobile).replace(/\D/g, "").slice(-10) ? "Must be different from the mobile number" : ""),
	},
	father_email: email, mother_email: email, guardian_email: email,
	father_name: name, mother_name: name, guardian_name: name, city: name,
	nationality: name, religion: name, class_xii_city: name, llb_city: name,
	id_proof_number: {
		maxlength: 20, upper: true,
		check: (v, d) => {
			const rule = ID_RULES[d.id_proof_type];
			return !rule || rule[0].test(v.toUpperCase().replace(/[\s-]/g, "")) ? "" : `For ${d.id_proof_type}: ${rule[1]}`;
		},
	},
	date_of_birth: {
		check: (v) => {
			const dt = new Date(`${v}T00:00:00`);
			return !isNaN(dt) && dt.getFullYear() >= 1950 && dt < new Date() ? "" : "Enter a valid date of birth";
		},
	},
	// the LL.B. may be next year's while its result is awaited (validateSubmission checks a completed one)
	class_x_year: year, llb_year: xiiYear,
	class_xii_year: { ...xiiYear, check: (v, d) => xiiYear.check(v) || (+v <= +(d.class_x_year || 0) ? "Must be after the Class X year" : "") },
	class_x_percentage: percent, class_xii_percentage: percent,
	llb_percentage: { ...percent, check: (v) => (percent.check(v) ? "Enter the % (0-100) or CGPA (0-10)" : "") },
	address: { maxlength: 300 },
};
// LLM concentration preferences: each concentration at most once
for (const f of CONCENTRATION_FIELDS) {
	FIELD_RULES[f] = {
		check: (v, d) => {
			const i = CONCENTRATION_FIELDS.findIndex((o) => o !== f && str(d[o]) === v);
			return i < 0 ? "" : `Already chosen as preference ${i + 1}`;
		},
	};
}

/** Parents are required unless both parents' details are unavailable; then the guardian is. */
export function isRequired(req, draft) {
	const unavailable = draft.parents_unavailable === "Yes";
	if (req === "parents") return !unavailable;
	// a parent's mobile / email: not needed when that parent is deceased (asked of both programmes since 2026-12-28)
	if (req === "father" || req === "mother") return !unavailable && draft[`${req}_deceased`] !== "Yes";
	if (req === "guardian") return unavailable;
	// LL.M.: marks and the degree certificate only for a completed LL.B. (not an awaited result)
	if (req === "llb_completed") return draft.llb_status !== LLB_AWAITING;
	return !!req;
}

/** A field to show: guardian fields when asked for; the degree certificate choice for a completed LL.B. */
export const fieldShown = (f, draft) =>
	(f[4] !== "guardian" || guardianShown(draft)) && (f[0] !== "llb_certificate_type" || draft.llb_status !== LLB_AWAITING);

/** The guardian fields are shown only when asked for (or already filled). */
export const guardianShown = (draft) => draft.parents_unavailable === "Yes";

/** Format message for one field, or "" (locked CLAT fields and empty values are not checked). */
export function fieldError(f, draft, locked) {
	const rule = FIELD_RULES[f];
	if (!rule?.check || locked?.has(f)) return "";
	if (f.startsWith("guardian_") && !guardianShown(draft)) return "";
	const v = str(draft[f]);
	return v ? rule.check(v, draft) : "";
}

/** Clean typed input the way the field allows (digits only, upper case). */
export function cleanInput(f, value) {
	const rule = FIELD_RULES[f];
	let v = value ?? "";
	if (typeof v !== "string") return v;
	if (rule?.keep) v = v.replace(rule.keep, "");
	if (rule?.upper) v = v.toUpperCase();
	return v;
}

/**
 * Every problem before submitting: { errors: {field: message}, count }.
 * Keys "schooling" and decl_* are shown at those blocks.
 */
export function validateSubmission(state, draft, locked) {
	const p = state.profile;
	const errors = {};
	for (const section of formSchema(p)) {
		for (const [f, , , , req] of section.fields) {
			if (locked.has(f)) continue;
			if (isRequired(req, draft) && !str(draft[f])) errors[f] = "Required";
		}
	}
	for (const f of Object.keys(FIELD_RULES)) {
		const msg = fieldError(f, draft, locked);
		if (msg && !errors[f]) errors[f] = msg;
	}
	if (p.programme_level === "PG" && draft.llb_status !== LLB_AWAITING && Number(draft.llb_year) > THIS_YEAR) {
		errors.llb_year = `Cannot be in the future for a completed degree. If your LL.B. result is awaited, choose "${LLB_AWAITING}" under LL.B. result`;
	}
	if (draft.class_xii_status === "Passed" && !str(draft.class_xii_board)) errors.class_xii_board = "Required when Class XII is Passed";
	if (draft.is_bengaluru_resident === "Yes" && draft.hostel_required === "Yes") {
		errors.hostel_required = "Bengaluru residents are not given University accommodation: choose No";
	}
	if (p.is_karnataka_student) {
		const years = (draft.schooling || []).reduce(
			(t, r) => t + Math.max((parseInt(r.year_of_leaving, 10) || 0) - (parseInt(r.year_of_joining, 10) || 0), 0), 0);
		if (years < state.karnataka_min_years) {
			errors.schooling = `At least ${state.karnataka_min_years} years in Karnataka are needed; you have entered ${years}`;
		}
	}
	for (const [f] of DECLARATIONS) if (!draft[f]) errors[f] = "Please accept this declaration";
	return { errors, count: Object.keys(errors).length };
}
