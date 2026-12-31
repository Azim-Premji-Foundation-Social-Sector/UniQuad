// The public documents for the login page (every level) or a logged-in candidate (their level and
// "All"). Loaded once per level; an older answer never replaces a newer one.
import { reactive, watch } from "vue";
import { publicApi } from "../services/clat";
import { errorMessage } from "../../shared/clat/notify";

export function usePublicDocuments(level) {
	let seq = 0;
	const s = reactive({
		data: null,
		error: "",
		loading: false,
		async reload() {
			const mine = ++seq;
			s.loading = true;
			s.error = "";
			try {
				const rows = await publicApi.documents(level());
				if (mine === seq) s.data = rows;
			} catch (err) {
				if (mine === seq) s.error = errorMessage(err);
			} finally {
				if (mine === seq) s.loading = false;
			}
		},
	});
	watch(level, () => s.reload(), { immediate: true });
	return s;
}
