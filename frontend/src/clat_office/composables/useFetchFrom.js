// Frappe "fetch_from" on the generic record form, as the desk does it: when a Link changes, its
// dependent fields (fetch_from "<link>.<field>") are read from the linked record. Read-only and plain
// fetch fields are overwritten; "fetch_if_empty" ones only filled when empty. A new record that opens
// with a Link already set (default / prefill) is filled once. The read goes through getList, so the
// server applies the user's permissions; the server's own save still sets these fields too.
import { computed, watch } from "vue";
import { recordsApi } from "../services/records";

export function useFetchFrom(meta, doc, isNew) {
	// { linkField: { doctype, deps: [{ field, source }] } }
	const links = computed(() => {
		const fields = meta.value?.fields || [];
		const byName = Object.fromEntries(fields.filter((f) => f.fieldname).map((f) => [f.fieldname, f]));
		const out = {};
		for (const f of fields) {
			const [link, source] = String(f.fetch_from || "").split(".");
			const lf = byName[link];
			if (!source || !lf || lf.fieldtype !== "Link" || !lf.options) continue;
			(out[link] ||= { doctype: lf.options, deps: [] }).deps.push({ field: f, source });
		}
		return out;
	});

	const seq = {};
	async function apply(link, target) {
		const cfg = links.value[link];
		if (!cfg || !target) return;
		const value = target[link];
		const mine = (seq[link] = (seq[link] || 0) + 1);
		const overwrite = (f) => !f.fetch_if_empty || target[f.fieldname] === null || target[f.fieldname] === undefined || target[f.fieldname] === "";
		if (!value) {
			for (const { field } of cfg.deps) if (!field.fetch_if_empty) target[field.fieldname] = null;
			return;
		}
		let row;
		try {
			const { rows } = await recordsApi.list(cfg.doctype, {
				fields: [...new Set(cfg.deps.map((d) => d.source))],
				filters: { name: value },
				limit: 1,
			});
			row = rows[0];
		} catch {
			return; // no read access to the linked record: the server fills these on save
		}
		// a newer pick, or another record loaded meanwhile
		if (mine !== seq[link] || target !== doc.value || target[link] !== value || !row) return;
		for (const { field, source } of cfg.deps) if (overwrite(field)) target[field.fieldname] = row[source] ?? null;
	}

	// One watcher per Link with dependents. Only a change on the same record fetches: a reload or
	// Discard swaps the whole doc and keeps the values the server sent.
	watch(
		links,
		(map, _old, onCleanup) => {
			const stops = Object.keys(map).map((link) =>
				watch(
					() => [doc.value, doc.value?.[link]],
					([d, v], [oldD, oldV]) => d === oldD && v !== oldV && apply(link, d),
				),
			);
			if (isNew.value) for (const link of Object.keys(map)) if (doc.value?.[link]) apply(link, doc.value);
			onCleanup(() => stops.forEach((s) => s()));
		},
		{ immediate: true },
	);
}
