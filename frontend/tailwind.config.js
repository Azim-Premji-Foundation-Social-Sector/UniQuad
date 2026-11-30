import frappeUIPreset from "frappe-ui/tailwind";

const frappeUI = "./node_modules/frappe-ui/src";

/** @type {import('tailwindcss').Config} */
export default {
	presets: [frappeUIPreset],
	content: [
		"./src/**/*.{vue,js,ts}",
		`${frappeUI}/components/**/*.{vue,js,ts}`,
		`${frappeUI}/charts/**/*.{vue,js,ts}`,
		`${frappeUI}/composables/**/*.{vue,js,ts}`,
		`${frappeUI}/utils/**/*.{vue,js,ts}`,
	],
	// The app is mounted inside desk. Utilities only apply under `.slcm-fui`
	// (the page root and the overlay portal), and win over desk's own rules.
	// Base/preflight rules are scoped by ./postcss-scope.js.
	important: ".slcm-fui",
	// Desk (Bootstrap) has its own `.container`.
	corePlugins: { container: false },
	theme: {
		extend: {
			// Parent Portal colours: CSS variables set from Parent Portal Settings at runtime
			// (src/parent_portal/utils/theme.js + index.css), so they follow the admin's theme
			// and dark mode. Unused by the other apps.
			colors: {
				pp: {
					accent: "var(--pp-accent)",
					"accent-strong": "var(--pp-accent-strong)",
					"accent-soft": "var(--pp-accent-soft)",
					"accent-mid": "var(--pp-accent-mid)",
					"on-accent": "var(--pp-on-accent)",
					secondary: "var(--pp-secondary)",
					bg: "var(--pp-bg)",
					card: "var(--pp-card)",
					border: "var(--pp-border)",
					"nav-text": "var(--pp-nav-text)",
					"sidebar-bg": "var(--pp-sidebar-bg)",
					"sidebar-text": "var(--pp-sidebar-text)",
					success: "var(--pp-success)",
					"success-soft": "var(--pp-success-soft)",
					warning: "var(--pp-warning)",
					"warning-soft": "var(--pp-warning-soft)",
					danger: "var(--pp-danger)",
					"danger-soft": "var(--pp-danger-soft)",
					info: "var(--pp-info)",
					"info-soft": "var(--pp-info-soft)",
				},
			},
		},
	},
};
