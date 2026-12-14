// A small loader for pages that call the services directly: data / loading / error + reload.
// (The staff calls are plain functions in services/office.js, so this stays out of useCall's
// URL-based options; one request per reload, older responses are dropped.)
import { reactive } from "vue";
import { errorMessage } from "../../shared/clat/notify";

export function useAsync(fn, { immediate = true } = {}) {
	let seq = 0;
	const state = reactive({
		data: null,
		loading: false,
		error: "",
		async reload(...args) {
			const mine = ++seq;
			state.loading = true;
			state.error = "";
			try {
				const data = await fn(...args);
				if (mine === seq) state.data = data;
			} catch (err) {
				if (mine === seq) state.error = errorMessage(err);
			} finally {
				if (mine === seq) state.loading = false;
			}
		},
	});
	if (immediate) state.reload();
	return state;
}
