const { randomUUID } = require("node:crypto");
const path = require("node:path");
const { defineConfig, devices } = require("@playwright/test");

const baseURL = "http://127.0.0.1:8765";
process.env.BROWSER_TEST_DEVICE_KEY ??= randomUUID();

module.exports = defineConfig({
    testDir: "./tests",
    workers: 1,
    use: {
        baseURL,
        timezoneId: "Europe/Istanbul",
        trace: "retain-on-failure"
    },
    projects: [{ name: "chromium", use: devices["Desktop Chrome"] }],
    webServer: {
        command: "python -m scripts.browser.serve",
        cwd: path.resolve(__dirname, "../.."),
        url: `${baseURL}/api/v1/dashboard`,
        reuseExistingServer: false,
        gracefulShutdown: { signal: "SIGTERM", timeout: 5000 }
    }
});
