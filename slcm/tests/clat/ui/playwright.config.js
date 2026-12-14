// @ts-check
// CLAT bulk mail + portal Helpdesk end-to-end tests. See clat_bulk_mail_helpdesk.spec.js for how to run them.
const { defineConfig } = require("@playwright/test");

module.exports = defineConfig({
	testDir: __dirname,
	timeout: 60_000,
	retries: 0,
	outputDir: require("path").join(require("os").tmpdir(), "slcm-clat-e2e"),
	use: {
		baseURL: process.env.CLAT_BASE_URL || "http://127.0.0.1:8001",
		headless: process.env.CLAT_HEADED !== "1",
		screenshot: "only-on-failure",
		trace: "retain-on-failure",
	},
	reporter: [["list"]],
});
