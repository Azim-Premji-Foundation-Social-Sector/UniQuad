// Portal notifications for the Vue portals: call startNotifications() once from the layout.
//   - starts the feed (bell count, realtime, polling fallback) and keeps push in step
//   - a page opened from a notification carries ?n=<id>: mark it read, then drop it from the URL
//   - a push clicked while the app is open asks this window to go to its page
import { useNotificationFeed } from "./feed";

export { useNotificationFeed } from "./feed";
export { pushSignOut } from "./push";

export function startNotifications(portal, { user, router, portalPath }) {
	const feed = useNotificationFeed(portal);
	feed.start({ user });

	const markFromUrl = (to) => {
		const n = to.query?.n;
		if (!n || typeof n !== "string") return;
		feed.markRead(n).catch(() => {});
		const query = { ...to.query };
		delete query.n;
		router.replace({ path: to.path, query, hash: to.hash });
	};
	router.isReady().then(() => markFromUrl(router.currentRoute.value));
	router.afterEach((to) => markFromUrl(to));

	if ("serviceWorker" in navigator) {
		navigator.serviceWorker.addEventListener("message", (e) => {
			const url = e.data?.type === "slcm-navigate" ? e.data.url : "";
			if (typeof url === "string" && url.startsWith(portalPath)) router.push(url);
		});
	}
	return feed;
}
