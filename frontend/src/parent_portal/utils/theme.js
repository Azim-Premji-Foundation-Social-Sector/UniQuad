// Parent Portal Settings → the page's look. Every appearance setting is applied here:
// colours (CSS variables read by index.css and tailwind's `pp-*` colours), font family and size,
// navbar height, sidebar width, corner style, density, logo/favicon/title and custom CSS.

const NAV_BG_LIGHT = "#fafafa"; // the navbar stays light, as on the old portal

/** Apply the settings to <body> (the .slcm-fui scope). */
export function applyTheme(s = {}) {
	const body = document.body;
	const set = (name, value) => value && body.style.setProperty(name, value);
	const primary = hex(s.primary_color, "#920c24");

	set("--pp-primary-base", primary);
	set("--pp-secondary-base", hex(s.secondary_color, "#c9a84c"));
	set("--pp-bg-light", hex(s.background_color, "#f0f2f5"));
	set("--pp-card-light", hex(s.card_background, "#ffffff"));
	set("--pp-sidebar-bg-light", hex(s.sidebar_bg_color, "#ffffff"));
	// Text colours only when they are readable on their background (a white navbar text on the
	// light navbar used to vanish); otherwise the brand colour / default grey.
	set("--pp-nav-text-light", readable(s.nav_text_color, NAV_BG_LIGHT) ? hex(s.nav_text_color) : primary);
	set(
		"--pp-sidebar-text-light",
		readable(s.sidebar_text_color, hex(s.sidebar_bg_color, "#ffffff")) ? hex(s.sidebar_text_color) : "#475569",
	);
	set("--pp-success-base", hex(s.success_color, "#008000"));
	set("--pp-warning-base", hex(s.warning_color, "#d97706"));
	set("--pp-danger-base", hex(s.danger_color, "#920c24"));
	set("--pp-info-base", hex(s.info_color, "#0369a1"));
	set("--pp-grade-excellent-base", hex(s.grade_excellent_color, "#16a34a"));
	set("--pp-grade-good-base", hex(s.grade_good_color, "#0369a1"));
	set("--pp-grade-average-base", hex(s.grade_average_color, "#d97706"));
	set("--pp-grade-fail-base", hex(s.grade_fail_color, "#dc2626"));
	set("--pp-grade-default-base", hex(s.grade_color, "#000000"));

	set("--pp-nav-h", s.nav_height_css || "62px");
	set("--pp-sidebar-w", s.sidebar_width_css || "256px");
	set("--pp-radius", s.corner_radius_css || "16px");
	set("--pp-font", fontStack(s));
	// frappe-ui sizes text in px, so "Font Size" scales the whole portal (like browser zoom)
	set("--pp-zoom", { Small: "0.93", Large: "1.07" }[s.font_size] || "1");

	body.classList.toggle("pp-compact", s.layout_density === "Compact");
	body.classList.add("pp-app");

	setCustomCss(s.custom_css || "");
	if (s.portal_favicon) setFavicon(s.portal_favicon);
}

/** Document title: "<page> · <portal title>". */
export function setTitle(page, settings = {}) {
	const portal = settings.portal_title || "Parent Portal";
	document.title = page ? `${page} · ${portal}` : portal;
}

function fontStack(s) {
	// Inter is frappe-ui's own (InterVar, bundled); the others come from Google Fonts (page <head>)
	if (!s.font_family || s.font_family === "Inter") return "InterVar, Inter, system-ui, -apple-system, sans-serif";
	return s.font_family_css || "system-ui, sans-serif";
}

function setCustomCss(css) {
	// textContent, never innerHTML: the setting is CSS only and cannot add markup
	let el = document.getElementById("pp-custom-css");
	if (!el) {
		el = document.createElement("style");
		el.id = "pp-custom-css";
		document.head.appendChild(el);
	}
	el.textContent = css;
}

function setFavicon(href) {
	let link = document.querySelector("link[rel='icon']");
	if (!link) {
		link = document.createElement("link");
		link.rel = "icon";
		document.head.appendChild(link);
	}
	link.href = href;
}

// ── Colour helpers ─────────────────────────────────────────────────────────────

function hex(value, fallback = "") {
	const v = String(value || "").trim();
	return /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(v) ? v : fallback;
}

function luminance(color) {
	let h = hex(color).slice(1);
	if (!h) return null;
	if (h.length === 3) h = [...h].map((c) => c + c).join("");
	const [r, g, b] = [0, 2, 4].map((i) => {
		const c = parseInt(h.slice(i, i + 2), 16) / 255;
		return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
	});
	return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast of 3:1 or better (large/bold text and icons). */
export function readable(fg, bg) {
	const a = luminance(fg);
	const b = luminance(bg);
	if (a === null || b === null) return false;
	return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) >= 3;
}
