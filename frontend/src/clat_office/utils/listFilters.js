// List filters for every office list, taken from the DocType: the fields ticked "In Standard
// Filter" in Desk (DocType or Customize Form) are the filters here too, so a change in Desk shows
// in the app without code. Values are kept per fieldname; "empty" means the filter is off.
export const ANY = "__any__"; // frappe-ui Select shows a placeholder for "", so "any" needs a real value
export const NOT_SET = "__not_set__";
export const FILTER_TYPES = ["Select", "Link", "Check", "Data", "Date"];

/** Fields ticked In Standard Filter (in form order); without any, the first 4 Select / Link / Check fields. */
export function filterFields(fields, skip = []) {
	const ok = (f) => f.fieldname && !f.hidden && FILTER_TYPES.includes(f.fieldtype) && !skip.includes(f.fieldname);
	const marked = fields.filter((f) => ok(f) && f.in_standard_filter);
	return marked.length ? marked : fields.filter((f) => ok(f) && ["Select", "Link", "Check"].includes(f.fieldtype)).slice(0, 4);
}

export const emptyValue = (f) => (f.fieldtype === "Link" ? null : ["Data", "Date"].includes(f.fieldtype) ? "" : ANY);
export const isEmpty = (v) => v === "" || v === ANY || v === null || v === undefined;

/** Select / Check choices: Any, the field's values, and Not set when the field may be left blank. */
export function selectOptions(f) {
	const any = { label: "Any", value: ANY };
	if (f.fieldtype === "Check") return [any, { label: "Yes", value: "Yes" }, { label: "No", value: "No" }];
	const raw = String(f.options || "").split("\n");
	return [any, ...raw.filter(Boolean).map((o) => ({ label: o, value: o })), ...(raw[0] === "" ? [{ label: "Not set", value: NOT_SET }] : [])];
}

/** [fieldname, operator, value] for every filter that is on. */
export function buildFieldFilters(fields, values) {
	const out = [];
	for (const f of fields) {
		const v = values[f.fieldname];
		if (isEmpty(v)) continue;
		if (v === NOT_SET) out.push([f.fieldname, "is", "not set"]);
		else if (f.fieldtype === "Check") out.push([f.fieldname, "=", v === "Yes" ? 1 : 0]);
		else if (f.fieldtype === "Data") out.push([f.fieldname, "like", `%${String(v).trim()}%`]);
		else out.push([f.fieldname, "=", v]);
	}
	return out;
}

// Custom filters (any field, as in Desk's Filter button): rows of { fieldname, op, value }.
const NO_FILTER = new Set(["Section Break", "Column Break", "Tab Break", "HTML", "Button", "Image", "Fold", "Heading",
	"Table", "Table MultiSelect", "Password", "Attach", "Attach Image", "Signature", "Geolocation", "Code", "Text Editor", "HTML Editor", "Markdown Editor", "JSON"]);
const NUMBER = new Set(["Int", "Float", "Currency", "Percent", "Date", "Datetime", "Time", "Rating", "Duration"]);

/** Fields a custom filter can use: every readable value field, by label. */
export const customFilterFields = (fields) =>
	fields.filter((f) => f.fieldname && f.label && !NO_FILTER.has(f.fieldtype)).sort((a, b) => a.label.localeCompare(b.label));

/** Operators for a field type: [value sent to the server, label]. */
export function operatorsFor(f) {
	const set = [["is_set", "is set"], ["not_set", "is not set"]];
	if (!f) return [];
	if (f.fieldtype === "Check") return [["=", "is"]];
	if (f.fieldtype === "Select" || f.fieldtype === "Link") return [["=", "equals"], ["!=", "not equals"], ["like", "contains"], ...set];
	if (NUMBER.has(f.fieldtype)) return [["=", "="], ["!=", "≠"], [">", ">"], ["<", "<"], [">=", "≥"], ["<=", "≤"], ...set];
	return [["like", "contains"], ["not like", "does not contain"], ["=", "equals"], ["!=", "not equals"], ...set];
}

/** A custom row as [fieldname, operator, value]; null while incomplete. */
export function customFilterTriple(f, row) {
	if (!f || !row.op) return null;
	if (row.op === "is_set") return [f.fieldname, "is", "set"];
	if (row.op === "not_set") return [f.fieldname, "is", "not set"];
	const v = row.value;
	if (f.fieldtype === "Check") return [f.fieldname, "=", v === "No" ? 0 : 1];
	if (v === "" || v === null || v === undefined) return null;
	if (row.op === "like" || row.op === "not like") return [f.fieldname, row.op, `%${String(v).trim()}%`];
	return [f.fieldname, row.op, v];
}

export function buildCustomFilters(fields, rows) {
	const byName = Object.fromEntries(fields.map((f) => [f.fieldname, f]));
	return (rows || []).map((r) => customFilterTriple(byName[r.fieldname], r)).filter(Boolean);
}

/** Custom filter rows from the address (?cf=, JSON); anything else is no filter. */
export function parseCustomRows(cf) {
	try {
		const rows = JSON.parse(cf || "[]");
		return Array.isArray(rows) ? rows.filter((r) => r && typeof r.fieldname === "string" && typeof r.op === "string") : [];
	} catch {
		return [];
	}
}
