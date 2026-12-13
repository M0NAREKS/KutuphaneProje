const { randomUUID } = require("node:crypto");
const path = require("node:path");
const { defineConfig, devices } = require("@playwright/test");

const baseURL = "http://127.0.0.1:8765";
const secureURL = "https://127.0.0.1:8766";
process.env.BROWSER_TEST_DEVICE_KEY ??= randomUUID();
process.env.BROWSER_TEST_STAFF_PASSWORD ??= randomUUID();

const server = {
    cwd: path.resolve(__dirname, "../.."),
    reuseExistingServer: false,
    gracefulShutdown: { signal: "SIGTERM", timeout: 5000 }
};

module.exports = defineConfig({
    testDir: "./tests",
    workers: 1,
    use: {
        baseURL,
        timezoneId: "Europe/Istanbul",
        trace: "retain-on-failure"
    },
    projects: [
        {
            name: "chromium",
            testIgnore: "**/auth.spec.js",
            use: devices["Desktop Chrome"],
            webServer: { ...server, command: "python -m scripts.browser.serve", url: `${baseURL}/api/v1/dashboard` }
        },
        {
            name: "chromium-https",
            testMatch: "**/auth.spec.js",
            use: { ...devices["Desktop Chrome"], baseURL: secureURL, ignoreHTTPSErrors: true, trace: "off" },
            webServer: {
                ...server,
                command: "python -m scripts.browser.serve --secure",
                url: `${secureURL}/api/v1/auth/session`,
                ignoreHTTPSErrors: true
            }
        }
    ]
});
