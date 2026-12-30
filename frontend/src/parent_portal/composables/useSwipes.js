import { reactive, watch } from "vue";
import { parentPortalApi } from "../services/parentPortal";
import { session } from "../stores/session";

const PAGE = 50;

/**
 * The ward's RFID entry / exit history, newest first: the first page loads at once, "Load more"
 * appends the next one, and changing the date range (or the ward) starts again.
 * `lazy`: nothing loads until open() (the dashboard's Entry / exit dialog).
 */
export function useSwipes({ lazy = false } = {}) {
	const state = reactive({
		items: [],
		total: 0,
		hasMore: false,
		loading: false,
		error: null,
		fromDate: "",
		toDate: "",
		loaded: false,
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
			state.loaded = true;
		} catch (err) {
			if (mine === seq) state.error = err;
		} finally {
			if (mine === seq) state.loading = false;
		}
	}

	// A new ward starts again; a lazy list that was never opened stays unloaded
	watch(
		() => session.activeWard,
		() => {
			if (lazy && !state.loaded) return;
			state.items = [];
			load();
		},
		{ immediate: !lazy },
	);

	return {
		state,
		reload: () => load(),
		/** Load the first page once (a lazy list, when its dialog opens) */
		open: () => (state.loaded || state.loading ? null : load()),
		more: () => load(true),
		setRange(from, to) {
			state.fromDate = from || "";
			state.toDate = to || "";
			load();
		},
	};
}
