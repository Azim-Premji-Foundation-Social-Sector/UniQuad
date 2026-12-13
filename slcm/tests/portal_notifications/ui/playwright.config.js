// @ts-check
// Portal notifications end-to-end tests. See portal_notifications.spec.js for how to run them.
let defineConfig;
try {
	({ defineConfig } = require("@playwright/test"));
} catch {
	({ defineConfig } = require("playwright/test"));
}

module.exports = defineConfig({
	testDir: __dirname,
	timeout: 60_000,
	retries: 0,
	workers: 1, // the tests share three test users and their notifications
	outputDir: require("path").join(require("os").tmpdir(), "slcm-portal-notifications-e2e"),
	use: {
		baseURL: process.env.NT_BASE_URL || "http://127.0.0.1:8001",
		headless: process.env.NT_HEADED !== "1",
		screenshot: "only-on-failure",
		trace: "retain-on-failure",
	},
	reporter: [["list"]],
});
