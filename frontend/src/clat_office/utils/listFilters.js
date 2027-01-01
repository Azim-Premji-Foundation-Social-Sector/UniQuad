// List filters for every office list, taken from the DocType: the fields ticked "In Standard
// Filter" in Desk (DocType or Customize Form) are the filters here too, so a change in Desk shows
// in the app without code. Values are kept per fieldname; "empty" means the filter is off.
// Select, Link and Check filters take several values (an array): a record matches any of them.
export const NOT_SET = "__not_set__";
export const FILTER_TYPES = ["Select", "Link", "Check", "Data", "Date"];

/** Fields ticked In Standard Filter (in form order); without any, the first 4 Select / Link / Check fields. */
export function filterFields(fields, skip = []) {
	const ok = (f) => f.fieldname && !f.hidden && FILTER_TYPES.includes(f.fieldtype) && !skip.includes(f.fieldname);
	const marked = fields.filter((f) => ok(f) && f.in_standard_filter);
	return marked.length ? marked : fields.filter((f) => ok(f) && ["Select", "Link", "Check"].includes(f.fieldtype)).slice(0, 4);
}

/** A filter value as a list: one value (an older address) or several, blanks left out. */
export const toList = (v) => [].concat(v ?? []).filter((x) => x !== "" && x !== null && x !== undefined);
export const isMulti = (f) => ["Select", "Link", "Check"].includes(f.fieldtype);
export const emptyValue = (f) => (isMulti(f) ? [] : "");
export const isEmpty = (v) => !toList(v).length;

/** Select / Check choices: the field's values, and Not set when the field may be left blank. */
export function selectOptions(f) {
	if (f.fieldtype === "Check") return [{ label: "Yes", value: "Yes" }, { label: "No", value: "No" }];
	const raw = String(f.options || "").split("\n");
	return [...raw.filter(Boolean).map((o) => ({ label: o, value: o })), ...(raw[0] === "" ? [{ label: "Not set", value: NOT_SET }] : [])];
}

/** [fieldname, operator, value] for a field that holds any of `values`. */
export function anyOf(fieldname, values) {
	if (values.length === 1) return values[0] === NOT_SET ? [fieldname, "is", "not set"] : [fieldname, "=", values[0]];
	return [fieldname, "in", values.map((v) => (v === NOT_SET ? "" : v))]; // "" also finds fields never filled
}

/** [fieldname, operator, value] for every filter that is on. */
export function buildFieldFilters(fields, values) {
	const out = [];
	for (const f of fields) {
		const v = toList(values[f.fieldname]);
		if (!v.length) continue;
		if (f.fieldtype === "Check") v.length === 1 && out.push([f.fieldname, "=", v[0] === "Yes" ? 1 : 0]); // Yes and No: every record
		else if (isMulti(f)) out.push(anyOf(f.fieldname, v));
		else if (f.fieldtype === "Data") out.push([f.fieldname, "like", `%${String(v[0]).trim()}%`]);
		else out.push([f.fieldname, "=", v[0]]);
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
	if (f.fieldtype === "Select" || f.fieldtype === "Link") return [["=", "is one of"], ["!=", "is not one of"], ["like", "contains"], ...set];
	if (NUMBER.has(f.fieldtype)) return [["=", "="], ["!=", "≠"], [">", ">"], ["<", "<"], [">=", "≥"], ["<=", "≤"], ...set];
	return [["like", "contains"], ["not like", "does not contain"], ["=", "equals"], ["!=", "not equals"], ...set];
}

/** A custom row whose value is a list of ticked values (Select and Link, is / is not one of). */
export const isListRow = (f, op) => ["Select", "Link"].includes(f?.fieldtype) && ["=", "!="].includes(op);

/** A custom row as [fieldname, operator, value]; null while incomplete. */
export function customFilterTriple(f, row) {
	if (!f || !row.op) return null;
	if (row.op === "is_set") return [f.fieldname, "is", "set"];
	if (row.op === "not_set") return [f.fieldname, "is", "not set"];
	const v = row.value;
	if (f.fieldtype === "Check") return [f.fieldname, "=", v === "No" ? 0 : 1];
	if (isListRow(f, row.op)) {
		const values = toList(v);
		if (!values.length) return null;
		if (row.op === "=") return anyOf(f.fieldname, values);
		return values.length === 1 ? [f.fieldname, "!=", values[0]] : [f.fieldname, "not in", values];
	}
	if (isEmpty(v)) return null;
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
