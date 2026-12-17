// The signed-in user's notifications for one portal: unread count (the bell badge), the latest
// few (the bell's list) and live updates. One store per portal per page.
//
// Live updates: Frappe realtime (socket.io room of the user) sends "slcm_notifications" when a
// notification arrives or is read on another tab or device; the service worker posts a message
// when a push arrives. Without a socket (blocked proxy, dev server), the count is refreshed every
// 2 minutes while the page is visible and whenever it comes back to the foreground.
import { reactive } from "vue";
import { notificationsApi } from "./api";
import { pushSync } from "./push";

const stores = {};

export function useNotificationFeed(portal) {
	if (stores[portal]) return stores[portal];
	const api = notificationsApi(portal);
	const state = reactive({
		portal,
		unread: 0,
		// unread announcement notifications (the Announcements menu badge); parents have no such page
		announcements: 0,
		latest: [],
		loaded: false,
		error: false,
		// bumped on every change; pages that show the full list watch it to refresh
		version: 0,
	});

	let pending = null;
	async function refresh() {
		if (pending) return pending;
		const announcements = portal === "parent" ? Promise.resolve(0) : api.unreadAnnouncements();
		pending = Promise.all([api.unreadCount(), api.feed({ page_length: 6 }), announcements])
			.then(([count, page, unreadAnnouncements]) => {
				state.unread = Number(count) || 0;
				state.announcements = Number(unreadAnnouncements) || 0;
				state.latest = page.items || [];
				state.loaded = true;
				state.error = false;
			})
			.catch(() => {
				state.loaded = true;
				state.error = true;
			})
			.finally(() => {
				pending = null;
				state.version++;
			});
		return pending;
	}

	async function markRead(names, read = 1) {
		const list = (Array.isArray(names) ? names : [names]).filter(Boolean);
		if (!list.length) return;
		await api.markRead(list, read);
		await refresh();
	}
	// Opening the Announcements page reads them all; nothing to send when none is unread
	async function markAnnouncementsRead() {
		// Opened straight from a link, the page can mount before the first count arrives
		if (!state.loaded) await refresh();
		if (!state.announcements) return;
		await api.markAnnouncementsRead();
		await refresh();
	}
	async function markAllRead() {
		await api.markAllRead();
		await refresh();
	}
	async function dismiss(name, undo = 0) {
		await api.dismiss(name, undo);
		await refresh();
	}

	let started = false;
	function start({ user } = {}) {
		if (started) return;
		started = true;
		refresh();
		connectRealtime(portal, refresh);
		const poll = () => document.visibilityState === "visible" && refresh();
		setInterval(poll, 120000);
		document.addEventListener("visibilitychange", poll);
		if ("serviceWorker" in navigator) {
			navigator.serviceWorker.addEventListener("message", (e) => {
				const type = e.data?.type;
				if (type === "slcm-notification") refresh();
				if (type === "slcm-push-changed") pushSync(portal, user);
			});
		}
		// Keep this browser's push subscription in step (never asks for permission)
		setTimeout(() => pushSync(portal, user), 1500);
	}

	const store = { state, api, refresh, markRead, markAllRead, markAnnouncementsRead, dismiss, start };
	stores[portal] = store;
	return store;
}

async function connectRealtime(portal, onChange) {
	try {
		const config = await notificationsApi(portal).pushConfig();
		if (!config.sitename) return;
		const { io } = await import("socket.io-client");
		let host = window.location.origin;
		if (config.socketio_port) host = `${window.location.protocol}//${window.location.hostname}:${config.socketio_port}`;
		const socket = io(`${host}/${config.sitename}`, { withCredentials: true, reconnectionAttempts: 5 });
		socket.on("slcm_notifications", (data) => {
			if (!data || data.portal === portal) onChange();
		});
	} catch {
		/* polling still keeps the bell up to date */
	}
}
