const { randomUUID } = require("node:crypto");
const { expect, test } = require("@playwright/test");

const screens = [
    "index", "books", "members", "loans", "returns", "rfid", "devices", "events"
];

test("all eight screens let keyboard users skip the menu at phone width", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 700 });

    for (const screen of screens) {
        await page.goto("/" + screen + ".html");
        await page.keyboard.press("Tab");
        await expect(page.getByRole("link", { name: "Ana içeriğe geç" })).toBeFocused();
        await page.keyboard.press("Enter");
        await expect(page.getByRole("main")).toBeFocused();
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
    }

    const history = page.getByRole("region", { name: "RFID olay tablosu" });
    expect(await history.evaluate(element => element.scrollWidth > element.clientWidth)).toBe(true);
    await history.focus();
    await expect(history).toBeFocused();
});

test("a stalled device response times out and polling recovers", async ({ page }) => {
    await page.clock.install();
    await page.goto("/devices.html");
    await expect(page.locator("#device-list")).toContainText("GATE_01");

    let startRequest;
    const pendingRequest = new Promise(resolve => { startRequest = resolve; });
    let releaseRequest;
    const stall = new Promise(resolve => { releaseRequest = resolve; });
    await page.route("**/api/v1/devices", async route => {
        startRequest();
        await stall;
        await route.abort();
    }, { times: 1 });

    try {
        await page.clock.fastForward(5000);
        await pendingRequest;
        await page.clock.fastForward(10001);
        await expect(page.locator("#page-status")).toContainText("zaman aşımına uğradı");
        await expect(page.locator("#device-list")).toHaveClass(/stale-data/);
    } finally {
        releaseRequest();
    }

    await page.clock.fastForward(5000);
    await expect(page.locator("#page-status")).toHaveText("Cihaz bilgileri güncellendi.");
    await expect(page.locator("#device-list")).not.toHaveClass(/stale-data/);
});

test("RFID details are built only when expanded and keep keyboard focus", async ({ page }) => {
    const tags = Array.from({ length: 32 }, (_, index) => `AA${index.toString(16).toUpperCase()}`);
    const observed_at = new Date().toISOString();
    const event = {
        event_id: randomUUID(), device_id: "GATE_01", decision: "REVIEW", reason: null, rfid_tags: tags,
        observed_at, received_at: observed_at,
        results: tags.map(rfid_epc => ({
            rfid_epc, decision: "REVIEW", reason: "UNKNOWN_TAG", copy_id: null, book_title: null
        }))
    };
    const history = [event];
    await page.clock.install();
    await page.route("**/api/v1/gate/events?*", route => route.fulfill({ json: history }));
    await page.goto("/events.html");

    await expect(page.locator("#event-count")).toHaveText("1 olay bulundu.");
    await expect(page.locator(".tag-result")).toHaveCount(0);
    const button = page.getByRole("button", { name: "Olay ayrıntıları: " + event.event_id });
    await button.focus();
    await page.keyboard.press("Enter");
    await expect(button).toHaveAttribute("aria-expanded", "true");
    await expect(page.locator(".tag-result")).toHaveCount(32);

    history.unshift({ ...event, event_id: randomUUID() });
    await page.clock.fastForward(5000);
    await expect(page.locator("#event-count")).toHaveText("2 olay bulundu.");
    await expect(page.locator(".tag-result")).toHaveCount(32);
    await expect(button).toBeFocused();
    await expect(button).toHaveAttribute("aria-expanded", "true");
});

test("book creation ignores a second submission while waiting for confirmation", async ({ page, request }) => {
    const title = `E2E Pending ${randomUUID()}`;
    let writes = 0;
    let releaseRequest;
    const pending = new Promise(resolve => { releaseRequest = resolve; });
    await page.route("**/api/v1/books", async route => {
        if (route.request().method() === "POST") {
            writes++;
            await pending;
        }
        await route.continue();
    });
    await page.goto("/books.html");
    await expect(page.locator("#book-list")).toContainText("BK0001");
    await page.locator("#book-title").fill(title);
    await page.locator("#book-author").fill("E2E Author");
    await page.locator("#save-book").click();

    try {
        await expect(page.locator("#save-book")).toBeDisabled();
        await page.locator("#book-form").dispatchEvent("submit");
        expect(writes).toBe(1);
    } finally {
        releaseRequest();
    }

    await expect(page.locator("#form-message")).toContainText("Kitap kaydı oluşturuldu");
    const response = await request.get("/api/v1/books");
    expect((await response.json()).filter(book => book.title === title)).toHaveLength(1);
});

test("a committed book with a lost response cannot be submitted again until reload", async ({ page, request }) => {
    const title = `E2E Lost response ${randomUUID()}`;
    let markCommitted;
    const committed = new Promise(resolve => { markCommitted = resolve; });
    let releaseRequest;
    const stalled = new Promise(resolve => { releaseRequest = resolve; });
    await page.clock.install();
    await page.route("**/api/v1/books", async route => {
        if (route.request().method() !== "POST") {
            await route.continue();
            return;
        }
        const response = await route.fetch();
        markCommitted(response.status());
        await stalled;
        await route.abort();
    });

    try {
        await page.goto("/books.html");
        await expect(page.locator("#book-list")).toContainText("BK0001");
        await page.locator("#book-title").fill(title);
        await page.locator("#book-author").fill("E2E Author");
        await page.locator("#save-book").click();
        expect(await committed).toBe(201);
        await page.clock.fastForward(10001);
        await expect(page.locator("#form-message")).toContainText("zaman aşımına uğradı");
        await expect(page.locator("#page-status")).toContainText("Sayfayı yeniden yükleyip");
        await expect(page.locator("#save-book")).toBeDisabled();
        const response = await request.get("/api/v1/books");
        expect((await response.json()).filter(book => book.title === title)).toHaveLength(1);
    } finally {
        releaseRequest();
    }
});

test("RFID form rejects an oversized EPC without truncating it or transmitting it", async ({ page }) => {
    const epc = "A".repeat(257);
    let writes = 0;
    await page.route("**/api/v1/copies/*/rfid", async route => {
        writes++;
        await route.continue();
    });
    await page.goto("/rfid.html?barcode=BK0004");
    await expect(page.locator("#rfid-copy-result")).toContainText("BK0004");
    await page.locator("#rfid-epc").fill(epc);
    await page.locator("#rfid-save").click();
    await expect(page.locator("#rfid-result")).toContainText("en fazla 256 karakter");
    await expect(page.locator("#rfid-epc")).toHaveValue(epc);
    expect(writes).toBe(0);
});

test("dashboard starts the three independent reads together", async ({ page }) => {
    const requests = new Set();
    let releaseRequests;
    const pending = new Promise(resolve => { releaseRequests = resolve; });
    await page.route(/\/api\/v1\/(dashboard|devices|gate\/events)/, async route => {
        requests.add(new URL(route.request().url()).pathname);
        await pending;
        await route.continue();
    });

    try {
        await page.goto("/");
        await expect.poll(() => requests.size).toBe(3);
    } finally {
        releaseRequests();
    }
    await expect(page.locator("#page-status")).toContainText("Gerçek API modu");
});

test("device operations show hardware trouble and typed queue counts", async ({ page }) => {
    await page.route("**/api/v1/devices/health", route => route.fulfill({ json: [{
        id: "GATE_01",
        state: "degraded",
        health: {
            reader: "disconnected", gpio: "healthy", backend: "healthy", heartbeat: "healthy",
            queue: "degraded", output_mode: "mock", pending: 5, failed: 1
        }
    }] }));
    await page.goto("/devices.html");
    const card = page.locator(".device-card").filter({ hasText: "GATE_01" });
    await expect(card.locator(".device-detail").filter({ hasText: "Operasyon durumu" })).toContainText("Kısıtlı");
    await expect(card.locator(".device-detail").filter({ hasText: "RFID okuyucu" })).toContainText("Bağlantı yok");
    await expect(card.locator(".device-detail").filter({ hasText: "GPIO (simülasyon)" })).toContainText("Sağlıklı");
    await expect(card.locator(".device-detail").filter({ hasText: "Kuyrukta bekleyen / başarısız" })).toContainText("5 / 1");
});
