// Student Portal Settings → the page's look. Every appearance setting is applied here:
// colours (CSS variables read by index.css and tailwind's `sp-*` colours), navbar and sidebar
// colours, Sidebar Position / Width, font family and size, navbar height, corner style, density,
// favicon/title and custom CSS.

/** Apply the settings to <body> (the .slcm-fui scope). */
export function applyTheme(s = {}) {
	const body = document.body;
	const set = (name, value) => value && body.style.setProperty(name, value);
	const primary = hex(s.primary_color, "#920c24");

	set("--sp-primary-base", primary);
	set("--sp-secondary-base", hex(s.secondary_color, "#c9a84c"));
	set("--sp-bg-light", hex(s.background_color, "#f0f2f5"));
	set("--sp-card-light", hex(s.card_background, "#ffffff"));

	// Navbar (Theme Colors > Navbar Background / Text). A text colour that would be unreadable
	// on its background falls back to a readable one.
	const navBg = hex(s.nav_bg_color, "#ffffff");
	const navText = hex(s.nav_text_color, primary);
	set("--sp-nav-bg-light", navBg);
	set("--sp-nav-text-light", readable(navText, navBg) ? navText : readable(primary, navBg) ? primary : "#ffffff");

	// Sidebar (Theme Colors > Sidebar Background / Text); the active item is the Primary Colour
	const sideBg = hex(s.sidebar_bg_color, "#ffffff");
	const menuText = hex(s.sidebar_text_color, "#475569");
	set("--sp-sidebar-bg-light", sideBg);
	set("--sp-menu-text-light", readable(menuText, sideBg) ? menuText : readable("#475569", sideBg) ? "#475569" : "#ffffff");
	const sideDark = !readable("#0f172a", sideBg);
	set("--sp-menu-hover-bg-light", sideDark ? "rgba(255,255,255,0.1)" : `color-mix(in srgb, ${primary} 8%, transparent)`);
	set("--sp-menu-hover-text-light", sideDark ? "#ffffff" : readable(primary, sideBg) ? primary : "#0f172a");
	set("--sp-menu-active-text-light", "#ffffff");

	set("--sp-success-base", hex(s.success_color, "#16a34a"));
	set("--sp-warning-base", hex(s.warning_color, "#d97706"));
	set("--sp-danger-base", hex(s.danger_color, "#dc2626"));
	set("--sp-info-base", hex(s.info_color, "#0369a1"));
	set("--sp-grade-excellent-base", hex(s.grade_excellent_color, "#16a34a"));
	set("--sp-grade-good-base", hex(s.grade_good_color, "#0369a1"));
	set("--sp-grade-average-base", hex(s.grade_average_color, "#d97706"));
	set("--sp-grade-fail-base", hex(s.grade_fail_color, "#dc2626"));
	set("--sp-grade-default-base", hex(s.grade_color, "#000000"));

	set("--sp-nav-h", s.nav_height_css || "62px");
	set("--sp-sidebar-w", { Narrow: "210px", Wide: "290px" }[s.sidebar_width] || "260px");
	set("--sp-radius", { Sharp: "6px", Pill: "20px" }[s.corner_style] || "14px");
	set("--sp-radius-sm", { Sharp: "4px", Pill: "14px" }[s.corner_style] || "9px");
	set("--sp-font", s.font_family_css || "system-ui, sans-serif");
	// frappe-ui sizes text in px, so "Font Size" scales the whole portal (like browser zoom)
	set("--sp-zoom", { Small: "0.93", Large: "1.07" }[s.font_size] || "1");

	body.classList.toggle("sp-compact", s.layout_density === "Compact");
	body.classList.toggle("sp-right-sidebar", s.sidebar_position === "Right");
	body.classList.add("sp-app");

	setCustomCss(s.custom_css || "");
	if (s.portal_favicon) setFavicon(s.portal_favicon);
}

/** Status bar / browser chrome colour = the navbar's current background (light or dark mode). */
export function syncThemeColor() {
	const nav = document.querySelector(".sp-nav");
	const meta = document.querySelector('meta[name="theme-color"]');
	if (!nav || !meta) return;
	const bg = getComputedStyle(nav).backgroundColor;
	if (bg && bg !== "rgba(0, 0, 0, 0)") meta.setAttribute("content", bg);
}

/** Document title: "<page> · <portal title>". */
export function setTitle(page, settings = {}) {
	const portal = settings.portal_title || "Student Portal";
	document.title = page ? `${page} · ${portal}` : portal;
}

function setCustomCss(css) {
	// textContent, never innerHTML: the setting is CSS only and cannot add markup
	let el = document.getElementById("sp-custom-css");
	if (!el) {
		el = document.createElement("style");
		el.id = "sp-custom-css";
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

export function hex(value, fallback = "") {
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
