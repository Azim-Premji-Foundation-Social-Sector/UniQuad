// Web Push on this device, for one portal. Push is ON by default: once the browser allows
// notifications for the site, every portal start subscribes this browser (pushSync), unless this
// user turned push off on this device. The browser's own permission still needs one tap: the
// "Turn on notifications" card (PushPrompt.vue) or Settings › Turn on (pushSubscribe must run
// straight from that click). The subscription belongs to the portal's service worker (scope
// /parent, /faculty or /student), so each portal has its own.
//
// Shared devices: signing out unsubscribes this browser (pushSignOut). The next person who signs
// in gets their own subscription by default; a "Turn off" is remembered per user and device.
import { notificationsApi } from "./api";

const SW = {
	parent: { url: "/parent-portal-sw.js", scope: "/parent" },
	faculty: { url: "/faculty-portal-sw.js", scope: "/faculty" },
	student: { url: "/student-portal-sw.js", scope: "/student" },
};

const ua = navigator.userAgent || "";
export const isIOS = /iphone|ipad|ipod/i.test(ua) || (/macintosh/i.test(ua) && navigator.maxTouchPoints > 1);
export const isStandalone = () =>
	window.matchMedia?.("(display-mode: standalone)").matches || window.navigator.standalone === true;

/**
 * What this browser can do:
 *   "ok"             push works here
 *   "needs-install"  iPhone / iPad: only an app added to the Home Screen gets push (iOS 16.4+)
 *   "insecure"       plain http (not localhost): browsers only allow push over HTTPS
 *   "unsupported"    no Push API (older browsers, some in-app browsers)
 */
export function pushSupport() {
	if (!window.isSecureContext) return "insecure";
	const hasApi = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
	if (isIOS && !isStandalone()) return "needs-install";
	return hasApi ? "ok" : "unsupported";
}

export const permission = () => (typeof Notification !== "undefined" ? Notification.permission : "default");

// Set when this user turned push off on this device: the only thing that stops the default.
function optOutKey(portal, user) {
	return `slcm-push-off:${portal}:${user || ""}`;
}
function setOptedOut(portal, user, off) {
	try {
		if (off) localStorage.setItem(optOutKey(portal, user), "1");
		else localStorage.removeItem(optOutKey(portal, user));
	} catch {
		/* storage blocked */
	}
}
/** True when this user turned push off on this device (so it isn't switched back on by itself). */
export function pushOptedOut(portal, user) {
	try {
		return localStorage.getItem(optOutKey(portal, user)) === "1";
	} catch {
		return false;
	}
}

function keyBytes(base64url) {
	const pad = "=".repeat((4 - (base64url.length % 4)) % 4);
	const raw = atob((base64url + pad).replace(/-/g, "+").replace(/_/g, "/"));
	return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

function sameKey(sub, publicKey) {
	const current = sub?.options?.applicationServerKey;
	if (!current) return true; // the browser doesn't tell; trust it
	const a = new Uint8Array(current);
	const b = keyBytes(publicKey);
	return a.length === b.length && a.every((x, i) => x === b[i]);
}

async function registration(portal) {
	const { url, scope } = SW[portal];
	const existing = await navigator.serviceWorker.getRegistration(scope);
	if (existing) return existing;
	await navigator.serviceWorker.register(url, { scope });
	return navigator.serviceWorker.ready;
}

/** SHA-256 hex of the endpoint: how the server's device list names this browser. */
export async function endpointHash(endpoint) {
	if (!endpoint || !crypto?.subtle) return "";
	const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(endpoint));
	return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** This browser's current subscription for the portal, or null. */
export async function currentSubscription(portal) {
	if (pushSupport() !== "ok") return null;
	const reg = await navigator.serviceWorker.getRegistration(SW[portal].scope);
	return reg ? reg.pushManager.getSubscription() : null;
}

/**
 * Turn push on for this browser. Call it directly from the click handler: permission is asked
 * first, before any network call, so the browser still counts it as the user's own action.
 * Resolves "on" | "denied" | "dismissed"; throws with a readable message otherwise.
 */
const inFlight = {};
export function pushSubscribe(portal, user) {
	// One at a time per portal: the Turn on tap and the start-up sync can overlap
	if (!inFlight[portal]) inFlight[portal] = subscribe(portal, user).finally(() => delete inFlight[portal]);
	return inFlight[portal];
}

async function subscribe(portal, user) {
	if (pushSupport() !== "ok") throw new Error("This browser can't receive push notifications.");
	const result = permission() === "granted" ? "granted" : await Notification.requestPermission();
	if (result === "denied") return "denied";
	if (result !== "granted") return "dismissed";

	const api = notificationsApi(portal);
	const config = await api.pushConfig();
	if (!config.enabled || !config.public_key) throw new Error("Push notifications are switched off by the institution.");
	const reg = await registration(portal);
	let sub = await reg.pushManager.getSubscription();
	if (sub && !sameKey(sub, config.public_key)) {
		await sub.unsubscribe().catch(() => {});
		sub = null;
	}
	if (!sub) {
		sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(config.public_key) });
	}
	await api.register(sub.toJSON(), isStandalone());
	setOptedOut(portal, user, false);
	return "on";
}

/**
 * Turn push off for this browser (keeps the browser permission; the user can turn it on again).
 * optOut: false drops only a dead subscription (e.g. expired) and keeps the default-on choice.
 */
export async function pushUnsubscribe(portal, user, { optOut = true } = {}) {
	if (optOut) setOptedOut(portal, user, true);
	const sub = await currentSubscription(portal);
	if (!sub) return;
	const endpoint = sub.endpoint;
	await sub.unsubscribe().catch(() => {});
	await notificationsApi(portal).unregister({ endpoint }).catch(() => {});
}

/**
 * On every app start: push is on by default, so when the browser already allows notifications
 * this subscribes the browser (or re-registers its subscription: new owner after a shared-device
 * sign-in, rotated keys), unless this user turned push off here. Never asks for permission.
 */
export async function pushSync(portal, user) {
	try {
		if (pushSupport() !== "ok" || permission() !== "granted" || pushOptedOut(portal, user)) return;
		const sub = await currentSubscription(portal);
		// Once per tab session is enough (the server rate-limits registrations)
		const key = `slcm-push-synced:${portal}:${user || ""}`;
		if (sub && sessionGet(key) === sub.endpoint) return;
		await pushSubscribe(portal, user);
		const now = await currentSubscription(portal);
		if (now) sessionSet(key, now.endpoint);
	} catch {
		/* a sync problem must never disturb the page */
	}
}

function sessionGet(key) {
	try {
		return sessionStorage.getItem(key);
	} catch {
		return null;
	}
}
function sessionSet(key, value) {
	try {
		sessionStorage.setItem(key, value);
	} catch {
		/* storage blocked */
	}
}

/** Before signing out: this browser stops getting this user's notifications. */
export async function pushSignOut(portal) {
	try {
		const sub = await currentSubscription(portal);
		if (!sub) return;
		const endpoint = sub.endpoint;
		await Promise.race([
			Promise.all([sub.unsubscribe().catch(() => {}), notificationsApi(portal).unregister({ endpoint }).catch(() => {})]),
			new Promise((resolve) => setTimeout(resolve, 2500)),
		]);
	} catch {
		/* signing out must always work */
	}
}
