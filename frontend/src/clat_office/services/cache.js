// The last answers of the list calls, kept in memory for this page load. Going back to a menu shows
// its list at once while the same call runs again (useAsync `cacheKey`), so nothing stale stays on
// screen. Every write empties it (services/api.js): a list never shows its rows from before a change.
const MAX = 60;
const store = new Map();

export const recall = (key) => store.get(key);

export function remember(key, value) {
	store.delete(key); // re-added last: the oldest entry is the first to go
	store.set(key, value);
	if (store.size > MAX) store.delete(store.keys().next().value);
}

export const forgetAll = () => store.clear();
