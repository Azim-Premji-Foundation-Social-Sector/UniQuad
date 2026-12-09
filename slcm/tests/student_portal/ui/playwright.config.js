// @ts-check
// Student Portal end-to-end tests. See student_portal.spec.js for how to run them.
const { defineConfig } = require("@playwright/test");

module.exports = defineConfig({
	testDir: __dirname,
	timeout: 60_000,
	retries: 0,
	outputDir: require("path").join(require("os").tmpdir(), "slcm-student-portal-e2e"),
	use: {
		baseURL: process.env.STUDENT_PORTAL_BASE_URL || "http://127.0.0.1:8001",
		headless: process.env.STUDENT_PORTAL_HEADED !== "1",
		screenshot: "only-on-failure",
		trace: "retain-on-failure",
	},
	reporter: [["list"]],
});
