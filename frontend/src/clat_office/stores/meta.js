// Field layout + permissions per record type (office.get_record_meta), fetched once per page load.
import { recordsApi } from "../services/records";

const cache = new Map();

export function loadMeta(key) {
	if (!cache.has(key)) {
		const p = recordsApi.meta(key);
		p.catch(() => cache.delete(key)); // let a retry fetch again
		cache.set(key, p);
	}
	return cache.get(key);
}

/** The fields that hold a value (no layout breaks / HTML). */
export const VALUE_TYPES_SKIP = new Set(["Section Break", "Column Break", "Tab Break", "HTML", "Button", "Image", "Fold", "Heading"]);
export const valueFields = (fields) => fields.filter((f) => !VALUE_TYPES_SKIP.has(f.fieldtype));
