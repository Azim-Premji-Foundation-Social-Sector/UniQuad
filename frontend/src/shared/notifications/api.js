// Portal notifications API (slcm/api/portal_notifications.py), shared by the three portals.
// Reads are GET (the server refuses other methods for them), writes are POST with the CSRF token.
const M = "slcm.api.portal_notifications.";

function csrf() {
	if (window.csrf_token && window.csrf_token !== "{{ csrf_token }}") return window.csrf_token;
	if (window._sp_csrf) return window._sp_csrf; // student portal pages
	const m = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]*)/);
	return m ? decodeURIComponent(m[1]) : "";
}

function serverMessage(json, status) {
	let text = "";
	try {
		if (json._server_messages) text = JSON.parse(JSON.parse(json._server_messages)[0]).message;
	} catch {
		/* fall through */
	}
	if (!text && json.exception) text = String(json.exception).replace(/^[\w.]+:\s*/, "");
	const error = new Error((text || "Something went wrong. Please try again.").replace(/<[^>]*>/g, ""));
	error.status = status;
	error.exc_type = json.exc_type;
	return error;
}

async function request(method, path, params) {
	const query = new URLSearchParams();
	for (const [k, v] of Object.entries(params || {})) {
		if (v !== undefined && v !== null && v !== "") query.set(k, typeof v === "object" ? JSON.stringify(v) : String(v));
	}
	const url = `/api/method/${M}${path}`;
	let res;
	try {
		res =
			method === "GET"
				? await fetch(`${url}?${query}`, { credentials: "same-origin", headers: { Accept: "application/json" } })
				: await fetch(url, {
						method: "POST",
						credentials: "same-origin",
						headers: { Accept: "application/json", "X-Frappe-CSRF-Token": csrf() },
						body: query,
					});
	} catch {
		throw Object.assign(new Error("We couldn't reach the server. Check your internet connection."), { network: true });
	}
	const json = await res.json().catch(() => ({}));
	if (!res.ok) throw serverMessage(json, res.status);
	return json.message;
}

export function notificationsApi(portal) {
	const get = (path, params) => request("GET", path, { portal, ...params });
	const post = (path, params) => request("POST", path, { portal, ...params });
	return {
		unreadCount: () => get("get_unread_count"),
		unreadAnnouncements: () => get("get_unread_announcement_count"),
		markAnnouncementsRead: () => post("mark_announcements_read"),
		categories: () => get("get_categories"),
		feed: (params) => get("get_feed", params),
		markRead: (names, read = 1) => post("mark_read", { names, read }),
		markAllRead: () => post("mark_all_read"),
		dismiss: (name, undo = 0) => post("dismiss", { name, undo }),
		pushConfig: () => get("get_push_config"),
		register: (subscription, installed) => post("register_subscription", { subscription, installed: installed ? 1 : 0 }),
		unregister: (params) => post("unregister_subscription", params),
		devices: () => get("get_devices"),
		sendTest: (endpoint) => post("send_test", { endpoint }),
	};
}
