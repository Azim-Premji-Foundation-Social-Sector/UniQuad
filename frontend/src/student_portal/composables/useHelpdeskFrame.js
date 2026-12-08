// The Helpdesk app (same site) inside the portal's Helpdesk page:
//  - hides the Helpdesk's own sidebar and uses the portal's font and dark palette (injected CSS);
//  - follows the portal's light / dark mode (data-theme on its <html>), without touching the
//    Helpdesk's own saved theme;
//  - keeps the open ticket in the address bar (?hd=<path>), so a refresh or a shared link reopens
//    it. Only same-site /helpdesk paths are accepted.
// Student Portal additions (as the old support page): the portal's Google font is loaded inside the
// frame, the agent-only Student ID / Year quick filters are hidden, and the transcript fee "Pay"
// button takes the portal's accent colour.
import { onBeforeUnmount, ref } from "vue";

const STYLE_ID = "sp-hd-embed";

export function safeHelpdeskPath(p) {
	if (!p || typeof p !== "string") return null;
	if (p[0] !== "/" || p[1] === "/" || p.includes("\\")) return null;
	if (p !== "/helpdesk" && !p.startsWith("/helpdesk/")) return null;
	return p;
}

function css() {
	const vars = getComputedStyle(document.body);
	const font = vars.getPropertyValue("--sp-font").trim() || "system-ui, sans-serif";
	const accent = vars.getPropertyValue("--sp-accent").trim();
	const onAccent = vars.getPropertyValue("--sp-on-accent").trim() || "#ffffff";
	return [
		// Desktop layout: [sidebar, main] -> hide the sidebar. The Helpdesk's phone layout has the
		// main area as the only child, which must stay (hiding "the first child" blanked it).
		".flex.h-screen.w-screen > div:first-child:not(:only-child) { display: none !important; }",
		".flex.h-screen.w-screen > div:nth-child(2):last-child { flex: 1 1 100% !important; max-width: 100% !important; }",
		'[class*="border-r"][class*="bg-surface-menu-bar"] { display: none !important; }',
		`html, body, body *:not(svg):not(path) { font-family: ${font} !important; }`,
		// Student ID / Year quick filters are for agents (portal embed only)
		'.quick-filters > div:has(input[placeholder="Student ID"]), .quick-filters > div:has(input[placeholder="Year"]) { display: none !important; }',
		// Transcript fee "Pay" button in the portal's colour
		accent
			? `.rounded-lg.border.bg-surface-gray-1.p-4 > button { background: ${accent} !important; border-color: ${accent} !important; color: ${onAccent} !important; } .rounded-lg.border.bg-surface-gray-1.p-4 > button:disabled { opacity: .55; }`
			: "",
	].join("\n");
}

function addFont(doc, href) {
	if (!href || !/^https:\/\//.test(href) || doc.getElementById(`${STYLE_ID}-font`)) return;
	const link = doc.createElement("link");
	link.id = `${STYLE_ID}-font`;
	link.rel = "stylesheet";
	link.href = href;
	(doc.head || doc.documentElement).appendChild(link);
}

export function useHelpdeskFrame(frameRef, { onRoute, fontUrl = "" }) {
	const ready = ref(false);
	let themeObserver = null;
	let poll = null;
	let lastPath = null;

	const theme = () => (document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light");
	const frameDoc = () => {
		try {
			return frameRef.value?.contentDocument || null;
		} catch {
			return null;
		}
	};
	function syncTheme() {
		const doc = frameDoc();
		if (doc?.documentElement && doc.documentElement.getAttribute("data-theme") !== theme()) {
			doc.documentElement.setAttribute("data-theme", theme());
		}
	}
	function syncRoute() {
		let loc;
		try {
			loc = frameRef.value?.contentWindow?.location;
		} catch {
			return;
		}
		if (!loc || loc.href === "about:blank") return;
		const path = safeHelpdeskPath(loc.pathname + loc.search + loc.hash);
		if (path && path !== lastPath) {
			lastPath = path;
			onRoute(path);
		}
	}

	function onLoad() {
		ready.value = true;
		const doc = frameDoc();
		if (!doc) return;
		if (!doc.getElementById(STYLE_ID)) {
			const style = doc.createElement("style");
			style.id = STYLE_ID;
			style.textContent = css();
			(doc.head || doc.documentElement).appendChild(style);
		}
		addFont(doc, fontUrl);
		syncTheme();
		// The Helpdesk sets its own theme on start: put ours back whenever it changes
		new MutationObserver(syncTheme).observe(doc.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
		syncRoute();
	}

	// Portal theme switches → the frame follows
	themeObserver = new MutationObserver(syncTheme);
	themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
	// The Helpdesk changes route without any event the page can hear; a cheap same-site check
	poll = setInterval(syncRoute, 1000);

	onBeforeUnmount(() => {
		themeObserver?.disconnect();
		clearInterval(poll);
	});
	return { ready, onLoad };
}
