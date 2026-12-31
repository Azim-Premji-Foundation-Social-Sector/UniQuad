// The office app's name, logo, colour and fonts (CLAT Admission Settings → Appearance, sent in the
// boot as `appearance`). Applied as the CSS variables the app already uses: --clat-accent* (the
// tailwind `clat-*` colours) and --clat-font-body / --clat-font-heading (office.css).
import { reactive } from "vue";

export const DEFAULT_APPEARANCE = {
	app_name: "CLAT Admissions",
	app_logo: "",
	brand_color: "#920C24",
	body_font: "Merriweather",
	heading_font: "Merriweather",
};

// Google Fonts offered in Settings (the same list as the Select options), with the weights each
// family has: asking Google for a weight a family lacks fails the whole request.
export const FONTS = {
	Merriweather: { weights: "300;400;700;900", fallback: "Georgia, 'Times New Roman', serif" },
	Inter: { weights: "400;500;600;700", fallback: "system-ui, sans-serif" },
	Roboto: { weights: "400;500;700", fallback: "system-ui, sans-serif" },
	"Open Sans": { weights: "400;500;600;700", fallback: "system-ui, sans-serif" },
	Lato: { weights: "400;700;900", fallback: "system-ui, sans-serif" },
	Poppins: { weights: "400;500;600;700", fallback: "system-ui, sans-serif" },
	"Noto Sans": { weights: "400;500;600;700", fallback: "system-ui, sans-serif" },
	Lora: { weights: "400;500;600;700", fallback: "Georgia, serif" },
	"Source Serif 4": { weights: "400;600;700", fallback: "Georgia, serif" },
	"Playfair Display": { weights: "400;600;700", fallback: "Georgia, serif" },
	"System Default": { weights: "", fallback: "system-ui, -apple-system, 'Segoe UI', sans-serif" },
};

export const COLOR_PRESETS = [
	{ name: "Maroon", value: "#920C24" },
	{ name: "Navy", value: "#1E3A8A" },
	{ name: "Teal", value: "#0F766E" },
	{ name: "Forest", value: "#166534" },
	{ name: "Purple", value: "#6B21A8" },
	{ name: "Charcoal", value: "#374151" },
];

// The appearance in use, for the top bar's name and logo.
export const appearance = reactive({ ...DEFAULT_APPEARANCE });

// ----- colour

function parseHex(hex) {
	const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || "").trim());
	if (!m) return null;
	const n = parseInt(m[1], 16);
	return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

const mix = (rgb, target, amount) => rgb.map((c, i) => Math.round(c + (target[i] - c) * amount));
const css = (rgb) => `rgb(${rgb.join(" ")})`;

export const isValidHex = (hex) => !!parseHex(hex);

function luminance([r, g, b]) {
	const lin = (c) => {
		c /= 255;
		return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
	};
	return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
}

/** Contrast of white text on the colour (top bar, buttons). */
export function whiteTextContrast(hex) {
	const rgb = parseHex(hex);
	return rgb ? 1.05 / (luminance(rgb) + 0.05) : 0;
}

/** The accent shades the app uses, from one colour. */
export function accentShades(hex) {
	const base = parseHex(hex) || parseHex(DEFAULT_APPEARANCE.brand_color);
	return {
		accent: css(base),
		strong: css(mix(base, [0, 0, 0], 0.25)), // hover
		soft: css(mix(base, [255, 255, 255], 0.93)), // highlighted rows, active menu item
		onAccent: whiteTextContrast(hex) >= 3 ? "#ffffff" : "#1a0b0f",
	};
}

/** The 10-step strip shown under the colour picker. */
export function shadeStrip(hex) {
	const base = parseHex(hex) || parseHex(DEFAULT_APPEARANCE.brand_color);
	return [0.95, 0.85, 0.7, 0.5, 0.25, 0, -0.15, -0.3, -0.45, -0.6].map((a) =>
		css(a >= 0 ? mix(base, [255, 255, 255], a) : mix(base, [0, 0, 0], -a)),
	);
}

// ----- fonts

const loadedFonts = new Set(["Merriweather"]); // clat-office.html loads the default

export function loadFont(name) {
	const font = FONTS[name];
	if (!font?.weights || loadedFonts.has(name)) return;
	loadedFonts.add(name);
	const link = document.createElement("link");
	link.rel = "stylesheet";
	link.href = `https://fonts.googleapis.com/css2?family=${encodeURIComponent(name).replace(/%20/g, "+")}:wght@${font.weights}&display=swap`;
	document.head.appendChild(link);
}

export function fontStack(name) {
	if (!FONTS[name]) name = DEFAULT_APPEARANCE.body_font;
	return name === "System Default" ? FONTS[name].fallback : `'${name}', ${FONTS[name].fallback}`;
}

// ----- apply

/** Use these values app-wide (missing ones fall back to the defaults). */
export function applyAppearance(values = {}) {
	const next = { ...DEFAULT_APPEARANCE };
	for (const [key, value] of Object.entries(values || {})) if (value && key in next) next[key] = value;
	if (!isValidHex(next.brand_color)) next.brand_color = DEFAULT_APPEARANCE.brand_color;
	Object.assign(appearance, next);

	// on <body> (the .slcm-fui.clat-app scope root), so it outranks index.css's defaults
	const style = document.body.style;
	const shades = accentShades(next.brand_color);
	style.setProperty("--clat-accent", shades.accent);
	style.setProperty("--clat-accent-strong", shades.strong);
	style.setProperty("--clat-accent-soft", shades.soft);
	style.setProperty("--clat-on-accent", shades.onAccent);
	loadFont(next.body_font);
	loadFont(next.heading_font);
	style.setProperty("--clat-font-body", fontStack(next.body_font));
	style.setProperty("--clat-font-heading", fontStack(next.heading_font));
	document.title = next.app_name;
	document.querySelector('meta[name="theme-color"]')?.setAttribute("content", next.brand_color);
}
