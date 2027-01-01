// Search one DocType for a Link box (frappe.desk.search.search_link): { results, loading, search }.
// Only the latest search counts; `started` says whether the list was fetched at all.
import { reactive } from "vue";
import { recordsApi } from "../services/records";

export function useLinkSearch(doctype) {
	let seq = 0;
	const state = reactive({
		results: [],
		loading: false,
		started: false,
		async search(txt) {
			state.started = true;
			const mine = ++seq;
			state.loading = true;
			try {
				const rows = await recordsApi.searchLink(doctype(), txt);
				if (mine === seq) state.results = (rows || []).map((r) => ({ label: r.label || r.value, value: r.value, description: r.description || undefined }));
			} catch {
				if (mine === seq) state.results = [];
			} finally {
				if (mine === seq) state.loading = false;
			}
		},
	});
	return state;
}
