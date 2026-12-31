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
		// Calendar (Time Table page) ships from frappe-ui/experimental
		"./node_modules/frappe-ui/experimental/Calendar/**/*.{vue,js,ts}",
	],
	// The app is mounted inside desk. Utilities only apply under `.slcm-fui`
	// (the page root and the overlay portal), and win over desk's own rules.
	// Base/preflight rules are scoped by ./postcss-scope.js.
	important: ".slcm-fui",
	// hover: utilities only on devices that can hover: a tap on a phone no longer leaves a button
	// or row "hovered" (mobile-native). Mouse and trackpad behaviour is unchanged.
	future: { hoverOnlyWhenSupported: true },
	// Desk (Bootstrap) has its own `.container`.
	corePlugins: { container: false },
	theme: {
		extend: {
			// Parent Portal colours: CSS variables set from Parent Portal Settings at runtime
			// (src/parent_portal/utils/theme.js + index.css), so they follow the admin's theme
			// and dark mode. Unused by the other apps.
			// Faculty Portal colours (fp-*) work the same way from Faculty Portal Settings.
			colors: {
				// Faculty Portal: the same idea, from Faculty Portal Settings (src/faculty_portal/utils/theme.js)
				fp: {
					accent: "var(--fp-accent)",
					"accent-strong": "var(--fp-accent-strong)",
					"accent-soft": "var(--fp-accent-soft)",
					"accent-mid": "var(--fp-accent-mid)",
					"on-accent": "var(--fp-on-accent)",
					secondary: "var(--fp-secondary)",
					bg: "var(--fp-bg)",
					card: "var(--fp-card)",
					border: "var(--fp-border)",
					"nav-bg": "var(--fp-nav-bg)",
					"nav-text": "var(--fp-nav-text)",
					"nav-hover": "var(--fp-nav-hover)",
					"sidebar-bg": "var(--fp-sidebar-bg)",
					"menu-text": "var(--fp-menu-text)",
					"menu-hover-bg": "var(--fp-menu-hover-bg)",
					"menu-hover-text": "var(--fp-menu-hover-text)",
					"menu-active-bg": "var(--fp-menu-active-bg)",
					"menu-active-text": "var(--fp-menu-active-text)",
					success: "var(--fp-success)",
					"success-soft": "var(--fp-success-soft)",
					warning: "var(--fp-warning)",
					"warning-soft": "var(--fp-warning-soft)",
					danger: "var(--fp-danger)",
					"danger-soft": "var(--fp-danger-soft)",
					info: "var(--fp-info)",
					"info-soft": "var(--fp-info-soft)",
				},
				// Student Portal: the same idea, from Student Portal Settings (src/student_portal/utils/theme.js)
				sp: {
					accent: "var(--sp-accent)",
					"accent-strong": "var(--sp-accent-strong)",
					"accent-soft": "var(--sp-accent-soft)",
					"accent-mid": "var(--sp-accent-mid)",
					"on-accent": "var(--sp-on-accent)",
					secondary: "var(--sp-secondary)",
					bg: "var(--sp-bg)",
					card: "var(--sp-card)",
					border: "var(--sp-border)",
					"nav-bg": "var(--sp-nav-bg)",
					"nav-text": "var(--sp-nav-text)",
					"nav-hover": "var(--sp-nav-hover)",
					"sidebar-bg": "var(--sp-sidebar-bg)",
					"menu-text": "var(--sp-menu-text)",
					"menu-hover-bg": "var(--sp-menu-hover-bg)",
					"menu-hover-text": "var(--sp-menu-hover-text)",
					"menu-active-bg": "var(--sp-menu-active-bg)",
					"menu-active-text": "var(--sp-menu-active-text)",
					success: "var(--sp-success)",
					"success-soft": "var(--sp-success-soft)",
					warning: "var(--sp-warning)",
					"warning-soft": "var(--sp-warning-soft)",
					danger: "var(--sp-danger)",
					"danger-soft": "var(--sp-danger-soft)",
					info: "var(--sp-info)",
					"info-soft": "var(--sp-info-soft)",
					green: "var(--sp-green)",
					"green-soft": "var(--sp-green-soft)",
				},
				// CLAT admission portal (src/clat_portal): the University's maroon, set in its index.css
				clat: {
					accent: "var(--clat-accent)",
					"accent-strong": "var(--clat-accent-strong)",
					"accent-soft": "var(--clat-accent-soft)",
					"on-accent": "var(--clat-on-accent)",
				},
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
