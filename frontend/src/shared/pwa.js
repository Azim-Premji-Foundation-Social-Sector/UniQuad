// Installable app (PWA) helpers, shared by the Parent Portal (/parent-portal), the Faculty Portal
// (/faculty-portal) and the Student Portal (/student-portal) and their sign-in pages (/parent,
// /faculty, /student/login: the login app). Same
// behaviour as the Pathways app (apps/pathways frontend/src/utils/pwa.js): the page's HTML links
// the manifest and stashes Chrome's install event in window.__pwaInstallEvent in case it fires
// before this module loads; the manifest and the service worker are served from the site root
// (slcm/parent_portal/pwa.py, slcm/faculty_portal/pwa.py).
//
// One page belongs to one app: call configurePWA() before anything else here (the parent app's
// values are the defaults).

import { reactive } from "vue";

let started = false;

const APPS = {
	parent: { swUrl: "/parent-portal-sw.js", scope: "/parent" },
	faculty: { swUrl: "/faculty-portal-sw.js", scope: "/faculty" },
	student: { swUrl: "/student-portal-sw.js", scope: "/student" },
};

const config = { key: "parent", ...APPS.parent };

/** Pick the app this page belongs to: "parent", "faculty" or "student". */
export function configurePWA(key) {
	if (!APPS[key] || started) return;
	Object.assign(config, { key }, APPS[key]);
	pwa.installed = storageGet("localStorage", installedKey()) === "1";
}

// "Not now" lasts for this visit (tab session); the popup is back next time.
const dismissKey = () => `slcm-${config.key}-install-dismissed`;
// Set when this browser installs the app, so the popup isn't shown again.
const installedKey = () => `slcm-${config.key}-installed`;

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
	installed: storageGet("localStorage", installedKey()) === "1",
	// Install needs HTTPS (or localhost); on plain http there is nothing to offer.
	supported: window.isSecureContext,
	// The account menu's "Install app" reopens the popup.
	forceOpen: false,
	// The install popup is on screen: other popups in the same corner (PushPrompt) wait.
	promptOpen: false,
});

let deferredEvent = null;

function onInstallEvent(event) {
	event.preventDefault(); // keep Chrome's mini-infobar from racing our popup
	deferredEvent = event;
	pwa.canInstall = !pwa.isStandalone;
	// The browser only offers this when the app is NOT installed: clear a stale flag.
	pwa.installed = false;
	storageSet("localStorage", installedKey(), null);
}

function markInstalled() {
	deferredEvent = null;
	pwa.canInstall = false;
	pwa.installed = true;
	pwa.forceOpen = false;
	storageSet("localStorage", installedKey(), "1");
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
			navigator.serviceWorker.register(config.swUrl, { scope: config.scope }).catch((err) => {
				console.warn(`${config.key} portal: service worker registration failed`, err);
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
	storageSet("sessionStorage", dismissKey(), "1");
}

export function recentlyDismissed() {
	return storageGet("sessionStorage", dismissKey()) === "1";
}
