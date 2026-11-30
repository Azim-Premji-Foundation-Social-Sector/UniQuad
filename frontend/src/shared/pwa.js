// Installable app (PWA) helpers, shared by the Parent Portal (/parent-portal) and its sign-in
// page (/parent, the login app). Same behaviour as the Pathways app (apps/pathways
// frontend/src/utils/pwa.js): the page's HTML links the manifest and stashes Chrome's install
// event in window.__pwaInstallEvent in case it fires before this module loads; the manifest and
// the service worker are served from the site root by slcm/parent_portal/pwa.py.

import { reactive } from "vue";

const SW_URL = "/parent-portal-sw.js";
const SW_SCOPE = "/parent";
// "Not now" lasts for this visit (tab session); the popup is back next time.
const DISMISS_KEY = "slcm-parent-install-dismissed";
// Set when this browser installs the app, so the popup isn't shown again.
const INSTALLED_KEY = "slcm-parent-installed";

const ua = navigator.userAgent || "";
// iPadOS reports itself as a Mac; touch support tells them apart.
const isIOS = /iphone|ipad|ipod/i.test(ua) || (/macintosh/i.test(ua) && navigator.maxTouchPoints > 1);
const isAndroid = /android/i.test(ua);
const isMacSafari =
	!isIOS && /macintosh/i.test(ua) && /safari/i.test(ua) && !/chrome|chromium|crios|edg|opr|firefox/i.test(ua);
const isEdge = /edg\//i.test(ua);
const hasPromptEvent = "onbeforeinstallprompt" in window;

// Which manual steps to show when the browser hasn't offered its own install dialog (yet).
// null: this browser can't install web apps (e.g. Firefox on desktop), so no popup at all.
function detectPlatform() {
	if (isIOS) return "ios";
	if (isAndroid) return "android";
	if (isMacSafari) return "mac-safari";
	if (hasPromptEvent) return isEdge ? "edge" : "chrome";
	return null;
}

function standalone() {
	return window.matchMedia?.("(display-mode: standalone)").matches || window.navigator.standalone === true;
}

// Even reading window.localStorage can throw when site data is blocked.
function storageGet(store, key) {
	try {
		return window[store].getItem(key);
	} catch {
		return null;
	}
}

function storageSet(store, key, value) {
	try {
		if (value === null) window[store].removeItem(key);
		else window[store].setItem(key, value);
	} catch {
		// storage blocked (private mode): nothing to remember
	}
}

export const pwa = reactive({
	// Chrome / Edge / Android offered the install dialog: one-click Install.
	canInstall: false,
	// Fallback steps for the browser menu / Share sheet.
	platform: detectPlatform(),
	isStandalone: standalone(),
	installed: storageGet("localStorage", INSTALLED_KEY) === "1",
	// Install needs HTTPS (or localhost); on plain http there is nothing to offer.
	supported: window.isSecureContext,
	// The account menu's "Install app" reopens the popup.
	forceOpen: false,
});

let deferredEvent = null;
let started = false;

function onInstallEvent(event) {
	event.preventDefault(); // keep Chrome's mini-infobar from racing our popup
	deferredEvent = event;
	pwa.canInstall = !pwa.isStandalone;
	// The browser only offers this when the app is NOT installed: clear a stale flag.
	pwa.installed = false;
	storageSet("localStorage", INSTALLED_KEY, null);
}

function markInstalled() {
	deferredEvent = null;
	pwa.canInstall = false;
	pwa.installed = true;
	pwa.forceOpen = false;
	storageSet("localStorage", INSTALLED_KEY, "1");
}

export function initPWA() {
	if (started) return;
	started = true;
	if (window.__pwaInstallEvent) onInstallEvent(window.__pwaInstallEvent);
	window.addEventListener("beforeinstallprompt", onInstallEvent);
	window.addEventListener("appinstalled", markInstalled);
	window.matchMedia?.("(display-mode: standalone)").addEventListener?.("change", () => {
		pwa.isStandalone = standalone();
	});

	// Chrome/Edge can tell us the app is already installed (manifest related_applications).
	navigator
		.getInstalledRelatedApps?.()
		.then((apps) => {
			if (apps?.length) markInstalled();
		})
		.catch(() => {});

	if ("serviceWorker" in navigator && window.isSecureContext) {
		const register = () =>
			navigator.serviceWorker.register(SW_URL, { scope: SW_SCOPE }).catch((err) => {
				console.warn("Parent Portal: service worker registration failed", err);
			});
		if (document.readyState === "complete") register();
		else window.addEventListener("load", register, { once: true });
	}
}

/** Can this browser install the app at all (one-click or by following steps)? */
export function installAvailable() {
	return pwa.supported && !pwa.isStandalone && !pwa.installed && (pwa.canInstall || !!pwa.platform);
}

/** Opens the browser's install dialog. Resolves true if the user accepted. */
export async function promptInstall() {
	if (!deferredEvent) return false;
	const event = deferredEvent;
	deferredEvent = null; // a prompt event can be used only once
	pwa.canInstall = false;
	try {
		await event.prompt();
		const { outcome } = await event.userChoice;
		if (outcome === "accepted") markInstalled();
		return outcome === "accepted";
	} catch {
		return false;
	}
}

export function openInstallGuide() {
	if (pwa.canInstall) promptInstall();
	else pwa.forceOpen = true;
}

export function dismissInstall() {
	pwa.forceOpen = false;
	storageSet("sessionStorage", DISMISS_KEY, "1");
}

export function recentlyDismissed() {
	return storageGet("sessionStorage", DISMISS_KEY) === "1";
}
