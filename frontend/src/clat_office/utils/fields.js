// Pure helpers for the generic record form: depends_on, defaults, list columns, display values.
import { fmtDate, fmtDT, money } from "../../shared/clat/format";

const inList = (list, v) => (list || []).includes(v);
const cint = (v) => parseInt(v, 10) || 0;

/**
 * Frappe depends_on: "fieldname" or "eval:<expression>". The expressions come from the DocType
 * definitions shipped with the app (developer-written, not user data), as in the desk.
 */
export function evalCondition(expr, doc, parent) {
	if (!expr) return true;
	try {
		if (expr.startsWith("eval:")) {
			// eslint-disable-next-line no-new-func
			return !!new Function("doc", "parent", "in_list", "cint", `return (${expr.slice(5)});`)(
				doc || {}, parent || doc || {}, inList, cint,
			);
		}
		return !!doc?.[expr];
	} catch {
		return true;
	}
}

export const isVisible = (f, doc, parent) => !f.hidden && evalCondition(f.depends_on, doc, parent);
export const isReadOnly = (f, doc, parent, locked) =>
	locked || !!f.read_only || (f.read_only_depends_on ? evalCondition(f.read_only_depends_on, doc, parent) : false);
export const isRequired = (f, doc, parent) =>
	!!f.reqd || (f.mandatory_depends_on ? evalCondition(f.mandatory_depends_on, doc, parent) : false);

const LIST_TYPES = new Set(["Table", "Table MultiSelect"]);

/** A new record with the DocType's defaults (skips session defaults like __user / Today). */
export function newDoc(fields) {
	const doc = {};
	for (const f of fields) {
		if (!f.fieldname) continue;
		if (LIST_TYPES.has(f.fieldtype)) doc[f.fieldname] = [];
		else if (f.default !== undefined && f.default !== null && !String(f.default).startsWith("__") && !["Today", "Now"].includes(f.default)) {
			doc[f.fieldname] = f.fieldtype === "Check" ? Number(f.default) : f.default;
		} else if (f.fieldtype === "Check") doc[f.fieldname] = 0;
	}
	return doc;
}

const NOT_IN_LIST = new Set(["Table", "Table MultiSelect", "Text Editor", "Small Text", "Long Text", "Text", "Code", "Attach", "Section Break", "Column Break", "Tab Break", "HTML", "Button"]);

/**
 * List columns: the DocType's "in list view" fields (max 6), or its first few plain fields.
 * The title field is left out before counting: the list shows it in its own first column.
 */
export function listColumns(fields, titleField = null) {
	const usable = fields.filter((f) => f.fieldname && f.fieldname !== titleField && !f.hidden && !NOT_IN_LIST.has(f.fieldtype));
	const marked = usable.filter((f) => f.in_list_view);
	return (marked.length ? marked : usable.slice(0, 4)).slice(0, 6);
}

/**
 * Child-table columns, picked like the desk grid: the "in list view" fields in order while their
 * column widths (default 2) fit in maxColumns (10, as the desk form), so the table shows what the desk form shows.
 */
export function gridColumns(fields, maxColumns = 10) {
	const marked = fields.filter((f) => f.fieldname && !f.hidden && !NOT_IN_LIST.has(f.fieldtype) && f.in_list_view);
	if (!marked.length) return listColumns(fields).slice(0, 4);
	const out = [];
	let used = 0;
	for (const f of marked) {
		used += Number(f.columns) || 2;
		if (used > maxColumns) break;
		out.push(f);
	}
	return out.length ? out : marked.slice(0, 1);
}

/** Fields offered as list filters: the DocType's standard filters, else its Select / Link / Check fields. */
export function filterFields(fields) {
	const ok = (f) => f.fieldname && !f.hidden && ["Select", "Link", "Check", "Data"].includes(f.fieldtype);
	const marked = fields.filter((f) => ok(f) && f.in_standard_filter);
	return (marked.length ? marked : fields.filter((f) => ok(f) && f.fieldtype !== "Data")).slice(0, 4);
}

export function display(f, v) {
	if (v === null || v === undefined || v === "") return "—";
	switch (f.fieldtype) {
		case "Check": return v ? "Yes" : "No";
		case "Date": return fmtDate(v);
		case "Datetime": return fmtDT(v);
		case "Currency": return money(v);
		default: return String(v);
	}
}

/** The fields that differ between two versions of a record (child tables compared whole). */
export function changedFields(before, after, fields) {
	const out = {};
	for (const f of fields) {
		if (!f.fieldname) continue;
		const a = before?.[f.fieldname];
		const b = after?.[f.fieldname];
		if (JSON.stringify(a ?? null) !== JSON.stringify(b ?? null)) out[f.fieldname] = b;
	}
	return out;
}

const isEmpty = (v) => (Array.isArray(v) ? !v.length : v === null || v === undefined || String(v).trim() === "");

/** Required fields left empty (visible, user-filled ones only), as labels. */
export function missingRequired(fields, doc, children) {
	const missing = [];
	for (const f of fields) {
		if (!f.fieldname || !isVisible(f, doc)) continue;
		// a read-only fetched field is set by the server on save (fetch_from), not by the user
		const serverSet = !!f.read_only && !!f.fetch_from;
		if (!serverSet && isRequired(f, doc) && f.fieldtype !== "Check" && isEmpty(doc[f.fieldname])) missing.push(f.label || f.fieldname);
		if (f.fieldtype === "Table" && Array.isArray(doc[f.fieldname])) {
			doc[f.fieldname].forEach((row, i) => {
				for (const cf of children?.[f.options] || []) {
					if (cf.fieldname && cf.fieldtype !== "Check" && isVisible(cf, row, doc) && isRequired(cf, row, doc) && isEmpty(row[cf.fieldname])) {
						missing.push(`${f.label} row ${i + 1}: ${cf.label}`);
					}
				}
			});
		}
	}
	return missing;
}

/** Split fields into tabs → sections → columns, as the desk lays them out. */
export function layout(fields) {
	const tabs = [];
	let tab, section, column;
	const newTab = (f) => {
		tab = { label: f?.label || "Details", key: f?.fieldname || "_main", sections: [] };
		tabs.push(tab);
		section = null;
		column = null; // fields right after a Tab Break belong to the new tab
	};
	const newSection = (f) => {
		if (!tab) newTab();
		section = { label: f?.label || "", key: f?.fieldname || `_s${tab.sections.length}`, field: f, columns: [] };
		tab.sections.push(section);
		column = null;
	};
	const newColumn = () => {
		if (!section) newSection();
		column = [];
		section.columns.push(column);
	};
	for (const f of fields) {
		if (f.fieldtype === "Tab Break") newTab(f);
		else if (f.fieldtype === "Section Break") newSection(f);
		else if (f.fieldtype === "Column Break") newColumn();
		else {
			if (!column) newColumn();
			column.push(f);
		}
	}
	return tabs
		.map((t) => ({ ...t, sections: t.sections.filter((s) => s.columns.some((c) => c.length)) }))
		.filter((t) => t.sections.length);
}
