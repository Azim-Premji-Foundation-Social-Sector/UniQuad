// "Needs attention" items for the Notifications page. A portal that has live alerts provides its
// list once in main.js: app.provide(ATTENTION_KEY, computedList). Portals that don't, show none.
import { computed, inject, reactive } from "vue";

export const ATTENTION_KEY = Symbol("nt-attention");

const NONE = computed(() => []);

export function useAttention() {
	return inject(ATTENTION_KEY, NONE);
}

// Live alerts have no stored record, so "read" is remembered in this browser, by the item's `key`
// (else its title). Portals put what changes into it (a count, a status, a percentage), so a
// changed alert shows as unread again.
const KEEP = 50;
const stores = {};

export function useAttentionSeen(portal) {
	if (stores[portal]) return stores[portal];
	const key = `slcm-attention-seen:${portal}`;
	const state = reactive({ keys: readKeys(key) });

	const isSeen = (item) => state.keys.includes(seenKey(item));
	const unseen = (items) => items.filter((a) => !isSeen(a));
	function markSeen(items) {
		const fresh = unseen(items).map(seenKey);
		if (!fresh.length) return;
		state.keys = [...fresh, ...state.keys].slice(0, KEEP);
		writeKeys(key, state.keys);
	}

	return (stores[portal] = { isSeen, unseen, markSeen });
}

const seenKey = (item) => item.key || item.title;

// Even reading localStorage can throw when site data is blocked: then nothing is remembered.
function readKeys(key) {
	try {
		const list = JSON.parse(localStorage.getItem(key) || "[]");
		return Array.isArray(list) ? list : [];
	} catch {
		return [];
	}
}

function writeKeys(key, keys) {
	try {
		localStorage.setItem(key, JSON.stringify(keys));
	} catch {
		/* storage blocked */
	}
}
