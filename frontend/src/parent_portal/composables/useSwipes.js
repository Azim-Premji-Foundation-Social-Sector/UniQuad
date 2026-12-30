import { reactive, watch } from "vue";
import { parentPortalApi } from "../services/parentPortal";
import { session } from "../stores/session";

const PAGE = 50;

/**
 * The ward's RFID entry / exit history, newest first: the first page loads at once, "Load more"
 * appends the next one, and changing the date range (or the ward) starts again.
 */
export function useSwipes() {
	const state = reactive({
		items: [],
		total: 0,
		hasMore: false,
		loading: false,
		error: null,
		fromDate: "",
		toDate: "",
	});

	let seq = 0;
	async function load(append = false) {
		const mine = ++seq;
		state.loading = true;
		state.error = null;
		try {
			const res = await parentPortalApi.swipes(session.activeWard, {
				start: append ? state.items.length : 0,
				page_length: PAGE,
				from_date: state.fromDate,
				to_date: state.toDate,
			});
			if (mine !== seq) return;
			state.items = append ? [...state.items, ...res.items] : res.items;
			state.total = res.total;
			state.hasMore = res.has_more;
		} catch (err) {
			if (mine === seq) state.error = err;
		} finally {
			if (mine === seq) state.loading = false;
		}
	}

	watch(() => session.activeWard, () => load(), { immediate: true });

	return {
		state,
		reload: () => load(),
		more: () => load(true),
		setRange(from, to) {
			state.fromDate = from || "";
			state.toDate = to || "";
			load();
		},
	};
}
