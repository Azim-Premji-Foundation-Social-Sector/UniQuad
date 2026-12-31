// One candidate record and its actions. Each action is a permission-checked action_* method on
// the server; the record comes back with the response, so the page shows the new state at once.
import { reactive } from "vue";
import { errorMessage, notify } from "../../shared/clat/notify";
import { officeApi } from "../services/office";

export function useCandidate(name) {
	const state = reactive({
		doc: null,
		loading: false,
		error: "",
		busy: "", // the action running now
		async load() {
			state.loading = true;
			state.error = "";
			try {
				state.doc = await officeApi.candidate(name);
			} catch (err) {
				state.error = errorMessage(err);
			} finally {
				state.loading = false;
			}
		},
		/** Run an action; throws on refusal (dialogs show it), toasts `done` on success. */
		async run(method, params = {}, done = "") {
			state.busy = method;
			try {
				const { result, doc } = await officeApi.candidateAction(name, method, params);
				if (doc) state.doc = doc;
				else await state.load();
				if (done) notify.success(done);
				return result;
			} finally {
				state.busy = "";
			}
		},
		/** Same, for buttons without a dialog: shows a refusal as a toast. */
		async tap(method, params, done) {
			try {
				return await state.run(method, params, done);
			} catch (err) {
				notify.error(err);
			}
		},
	});
	state.load();
	return state;
}
