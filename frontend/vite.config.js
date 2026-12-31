// Builds the frappe-ui apps of slcm (see README.md).
//
// Every app is one entry below. Output goes to slcm/public/frontend/ with
// hashed file names and one manifest.json; the server looks the current file
// names up by entry (slcm/utils/vite_assets.py). Code both apps use (vue,
// frappe-ui) lands in shared chunks.
//
// Runs as part of `bench build --app slcm` through the root package.json.

import path from "node:path";
import { fileURLToPath } from "node:url";
import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

const root = path.dirname(fileURLToPath(import.meta.url));
const outDir = path.resolve(root, "../slcm/public/frontend");

// name -> entry file. The manifest key is the path relative to frontend/.
const entries = {
	admission_dashboard: "src/admission_dashboard/main.js", // desk page /app/admission-dashboard
	login: "src/login/main.js", // web page /login (slcm/www/login.py), /parent, /faculty, /student/login
	parent_portal: "src/parent_portal/main.js", // web page /parent-portal (slcm/www/parent-portal.py)
	faculty_portal: "src/faculty_portal/main.js", // web page /faculty-portal (slcm/www/faculty_portal.py)
	student_portal: "src/student_portal/main.js", // web page /student-portal (slcm/www/student_portal.py)
	timetable: "src/timetable/main.js", // desk page /desk/timetable
	calendar_impact: "src/calendar_impact/main.js", // Institutional Calendar form: classes on its dates
	schedule_dialogs: "src/schedule_dialogs/main.js", // Classes list and Time Table page: Time Table Creation, Combine Class
	clat_portal: "src/clat_portal/main.js", // web page /clat-admission (slcm/www/clat-admission/index.py)
	clat_office: "src/clat_office/main.js", // web page /clat-office (slcm/www/clat_office.py), CLAT staff
};

export default defineConfig(({ mode }) => ({
	plugins: [vue()],
	base: "/assets/slcm/frontend/",
	resolve: {
		alias: { "@": path.resolve(root, "src") },
	},
	define: {
		"process.env.NODE_ENV": JSON.stringify(mode === "development" ? "development" : "production"),
	},
	build: {
		outDir,
		emptyOutDir: true,
		manifest: "manifest.json",
		sourcemap: mode === "development",
		chunkSizeWarningLimit: 1500,
		rollupOptions: {
			input: Object.fromEntries(
				Object.entries(entries).map(([name, file]) => [name, path.resolve(root, file)])
			),
			// Keep `mount` exported: the desk page imports the entry and calls it.
			preserveEntrySignatures: "exports-only",
			output: { chunkFileNames: "assets/shared-[hash].js" },
		},
	},
}));
