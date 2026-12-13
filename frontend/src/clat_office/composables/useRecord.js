// One record of the office app: load (or start a new one), track edits, save only what changed,
// delete. The server checks permission on every call; `meta.can` only shapes the buttons.
import { computed, reactive } from "vue";
import { recordsApi } from "../services/records";
import { loadMeta } from "../stores/meta";
import { changedFields, missingRequired, newDoc } from "../utils/fields";

const clone = (v) => JSON.parse(JSON.stringify(v ?? {}));
// Server-managed keys that must not be sent back on save
const SYSTEM = new Set(["creation", "modified", "modified_by", "owner", "docstatus", "idx", "doctype", "_user_tags", "_comments", "_assign", "_liked_by"]);

export function useRecord(key, name, { prefill = {} } = {}) {
	const state = reactive({ meta: null, doc: null, original: null, loading: true, error: "", saving: false });
	const isNew = computed(() => name === "new");
	const valueFields = computed(() => (state.meta?.fields || []).filter((f) => f.fieldname));
	const changes = computed(() => (state.doc && state.original ? changedFields(state.original, state.doc, valueFields.value) : {}));
	const dirty = computed(() => isNew.value || Object.keys(changes.value).length > 0);

	async function load({ quiet = false } = {}) {
		state.loading = !quiet || !state.doc; // quiet: refresh without unmounting the form
		state.error = "";
		try {
			state.meta = await loadMeta(key);
			const data = isNew.value
				? { ...newDoc(state.meta.fields), ...prefill }
				: await recordsApi.get(state.meta.doctype, state.meta.issingle ? state.meta.doctype : name);
			state.original = clone(data);
			state.doc = clone(data);
		} catch (err) {
			state.error = err;
		} finally {
			state.loading = false;
		}
	}

	/** Save; resolves with the saved record's name. Throws with a readable message on refusal. */
	async function save() {
		const missing = missingRequired(valueFields.value, state.doc, state.meta.children);
		if (isNew.value && state.meta.autoname_prompt && !String(state.doc.name || "").trim()) missing.unshift("Name");
		if (missing.length) throw new Error(`Fill in: ${missing.join(", ")}`);
		state.saving = true;
		try {
			let saved;
			if (isNew.value) {
				const body = Object.fromEntries(Object.entries(state.doc).filter(([k, v]) => !SYSTEM.has(k) && v !== undefined));
				saved = await recordsApi.insert(state.meta.doctype, body);
			} else {
				const target = state.meta.issingle ? state.meta.doctype : name;
				saved = await recordsApi.update(state.meta.doctype, target, changes.value);
			}
			state.original = clone(saved);
			state.doc = clone(saved);
			return saved.name;
		} finally {
			state.saving = false;
		}
	}

	async function remove() {
		await recordsApi.remove(state.meta.doctype, name);
	}

	const discard = () => (state.doc = clone(state.original));

	load();
	return { state, isNew, dirty, changes, load, save, remove, discard };
}
