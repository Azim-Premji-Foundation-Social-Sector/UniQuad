// Faculty Portal Settings → the page's look. Every appearance setting is applied here:
// colours (CSS variables read by index.css and tailwind's `fp-*` colours), Sidebar Theme and
// Position, font family and size, navbar height, sidebar width, corner style, density,
// favicon/title and custom CSS. The faculty member's own preferences (Settings page: font size,
// density, primary colour) are already merged into `s` by the server where the admin allows them.

/** Apply the settings to <body> (the .slcm-fui scope). */
export function applyTheme(s = {}) {
	const body = document.body;
	const set = (name, value) => value && body.style.setProperty(name, value);
	const primary = hex(s.primary_color, "#920c24");
	const darkSidebar = s.sidebar_theme === "Dark";

	set("--fp-primary-base", primary);
	set("--fp-secondary-base", hex(s.secondary_color, "#c9a84c"));
	set("--fp-bg-light", hex(s.background_color, "#f0f2f5"));
	set("--fp-card-light", hex(s.card_background, "#ffffff"));

	// Navbar: Sidebar Theme "Dark" paints it in the Primary Colour with the Navbar Text colour;
	// "Light" keeps it light with brand-coloured text (as the old portal did). A text colour
	// that would be unreadable on its background falls back to a readable one.
	const navBg = darkSidebar ? primary : "#fafafa";
	const navText = hex(s.nav_text_color, darkSidebar ? "#ffffff" : primary);
	set("--fp-nav-bg-light", navBg);
	set("--fp-nav-text-light", readable(navText, navBg) ? navText : darkSidebar ? "#ffffff" : primary);

	// Sidebar menu colours (Theme Colours > Menu …)
	const cardBg = hex(s.card_background, "#ffffff");
	const menuText = hex(s.sidebar_menu_text_color, "#475569");
	set("--fp-menu-text-light", readable(menuText, cardBg) ? menuText : "#475569");
	set("--fp-menu-hover-bg-light", hex(s.sidebar_menu_hover_bg_color, "#f0f4f8"));
	set("--fp-menu-hover-text-light", hex(s.sidebar_menu_hover_text_color, "#0f172a"));
	const activeText = hex(s.sidebar_active_text_color, "#ffffff");
	set("--fp-menu-active-text-light", readable(activeText, primary) ? activeText : "#ffffff");

	set("--fp-success-base", hex(s.success_color, "#16a34a"));
	set("--fp-warning-base", hex(s.warning_color, "#d97706"));
	set("--fp-danger-base", hex(s.danger_color, "#dc2626"));
	set("--fp-info-base", hex(s.info_color, "#0369a1"));
	set("--fp-grade-excellent-base", hex(s.grade_excellent_color, "#16a34a"));
	set("--fp-grade-good-base", hex(s.grade_good_color, "#0369a1"));
	set("--fp-grade-average-base", hex(s.grade_average_color, "#d97706"));
	set("--fp-grade-fail-base", hex(s.grade_fail_color, "#dc2626"));
	set("--fp-grade-default-base", hex(s.grade_color, "#000000"));

	set("--fp-nav-h", s.nav_height_css || "62px");
	set("--fp-sidebar-w", { Narrow: "210px", Wide: "290px" }[s.sidebar_width] || "260px");
	set("--fp-radius", { Sharp: "6px", Pill: "20px" }[s.corner_style] || "14px");
	set("--fp-radius-sm", { Sharp: "4px", Pill: "14px" }[s.corner_style] || "9px");
	set("--fp-font", s.font_family_css || "system-ui, sans-serif");
	// frappe-ui sizes text in px, so "Font Size" scales the whole portal (like browser zoom)
	set("--fp-zoom", { Small: "0.93", Large: "1.07" }[s.font_size] || "1");

	body.classList.toggle("fp-compact", s.layout_density === "Compact");
	body.classList.toggle("fp-sidebar-dark", darkSidebar);
	body.classList.toggle("fp-right-sidebar", s.sidebar_position === "Right");
	body.classList.add("fp-app");

	setCustomCss(s.custom_css || "");
	if (s.portal_favicon) setFavicon(s.portal_favicon);
}

/** Document title: "<page> · <portal title>". */
export function setTitle(page, settings = {}) {
	const portal = settings.portal_title || "Faculty Portal";
	document.title = page ? `${page} · ${portal}` : portal;
}

function setCustomCss(css) {
	// textContent, never innerHTML: the setting is CSS only and cannot add markup
	let el = document.getElementById("fp-custom-css");
	if (!el) {
		el = document.createElement("style");
		el.id = "fp-custom-css";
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
