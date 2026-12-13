const { randomUUID } = require("node:crypto");
const { expect, test } = require("@playwright/test");

test("dashboard loads live staff data by default", async ({ page, request }) => {
    const response = await request.get("/api/v1/dashboard");
    await expect(response).toBeOK();
    const dashboard = await response.json();

    await page.goto("/");
    await expect(page.locator("#page-status")).toContainText("Gerçek API modu");
    for (const field of [
        "total_copies", "active_loans", "active_members",
        "denied_events", "online_devices", "total_devices"
    ]) {
        await expect(page.locator("#" + field.replaceAll("_", "-")))
            .toHaveText(String(dashboard[field]));
    }
    await expect(page.locator("#device-status")).toContainText("GATE_01");
});

test("staff creates and edits books and copies, then links an RFID tag", async ({ page, request }) => {
    const barcode = "E2E/SHELF/1";
    await page.goto("/books.html");
    await expect(page.locator("#book-list")).toContainText("BK0001");
    await page.locator("#book-title").fill("E2E Book");
    await page.locator("#book-author").fill("E2E Author");
    await page.locator("#book-isbn").fill("9780000000000");
    await page.locator("#save-book").click();
    await expect(page.locator("#form-message")).toContainText("Kitap kaydı oluşturuldu");

    await page.locator("#edit-book").click();
    await page.locator("#book-title").fill("E2E Book Updated");
    await page.locator("#book-isbn").clear();
    await page.locator("#save-book").click();
    await expect(page.locator("#form-message")).toContainText("Kitap başarıyla güncellendi");

    await page.locator("#copy-barcode").fill(barcode);
    await page.locator("#save-copy").click();
    await expect(page.locator("#form-message")).toContainText("Fiziksel kopya başarıyla eklendi");
    await page.locator("#book-search").fill(barcode);
    const row = page.locator("#book-list tr");
    await expect(row).toHaveCount(1);
    await expect(row).toContainText("E2E Book Updated");
    await expect(row).toContainText("Mevcut");

    await page.locator("#copy-barcode").fill(barcode);
    await page.locator("#save-copy").click();
    await expect(page.locator("#form-message")).toContainText("Kayıt çakışması");
    await expect(row).toHaveCount(1);

    await row.getByRole("link", { name: "RFID Eşleştir" }).click();
    await expect(page.locator("#rfid-copy-result")).toContainText(barcode);
    await page.locator("#rfid-epc").fill("nope");
    await page.locator("#rfid-save").click();
    await expect(page.locator("#rfid-result")).toContainText("yalnızca 0-9 ve A-F");
    await page.locator("#rfid-epc").fill("0000abcd");
    await page.locator("#rfid-save").click();
    await expect(page.locator("#rfid-result")).toContainText("başarıyla eşleştirildi");
    await expect(page.locator("#rfid-copy-result")).toContainText("0000ABCD");

    const persisted = await request.get("/api/v1/copies/by-barcode", { params: { barcode } });
    await expect(persisted).toBeOK();
    expect(await persisted.json()).toMatchObject({
        barcode, title: "E2E Book Updated", isbn: null, rfid_epc: "0000ABCD"
    });
});

test("staff creates and edits a member, lends a book and records its return", async ({ page, request }) => {
    // A dot-segment card code must reach FastAPI unchanged from the browser.
    const cardUid = "..";
    await page.goto("/members.html");
    await expect(page.locator("#member-list")).toContainText("MEM0001");
    await page.locator("#full-name").fill("E2E Member");
    await page.locator("#card-uid").fill(cardUid);
    await page.locator("#save-member").click();
    await expect(page.locator("#form-message")).toContainText("Üye başarıyla eklendi");
    const member = page.locator("#member-list tr").filter({ hasText: "E2E Member" });
    await member.getByRole("button", { name: "Düzenle" }).click();
    await page.locator("#full-name").fill("E2E Member Updated");
    await page.locator("#save-member").click();
    await expect(member).toContainText("E2E Member Updated");

    await page.getByRole("link", { name: "Ödünç Al", exact: true }).click();
    await page.locator("#member-card").fill("MEM0003");
    await page.locator("#member-card").press("Enter");
    await expect(page.locator("#member-result")).toContainText("Pasif");
    await page.locator("#book-barcode").fill("BK0002");
    await page.locator("#book-barcode").press("Enter");
    await expect(page.locator("#copy-result")).toContainText("1984");
    await expect(page.locator("#borrow-button")).toBeDisabled();

    await page.locator("#member-card").fill(cardUid);
    await page.locator("#member-card").press("Enter");
    await expect(page.locator("#member-result")).toContainText("E2E Member Updated");
    await page.locator("#borrow-button").click();
    await expect(page.locator("#borrow-result")).toContainText("başarıyla ödünç verildi");
    await expect(page.locator("#borrow-button")).toBeDisabled();

    await page.getByRole("link", { name: "Üyeler", exact: true }).click();
    await member.getByRole("button", { name: "Ödünçler" }).click();
    await expect(page.locator("#member-loans")).toContainText("BK0002");

    await page.getByRole("link", { name: "İade", exact: true }).click();
    await page.locator("#return-barcode").fill("BK0002");
    await page.locator("#return-barcode").press("Enter");
    await expect(page.locator("#return-loan-details")).toContainText("E2E Member Updated");
    await page.locator("#return-button").click();
    await expect(page.locator("#return-result")).toContainText("başarıyla iade edildi");
    await expect(page.locator("#return-copy-result")).toContainText("Mevcut");
    await expect(page.locator("#return-button")).toBeDisabled();

    const response = await request.get("/api/v1/loans");
    await expect(response).toBeOK();
    const matchingLoans = (await response.json()).filter(loan => loan.barcode === "BK0002");
    expect(matchingLoans).toEqual([
        expect.objectContaining({ member_name: "E2E Member Updated", returned_at: expect.any(String) })
    ]);
});

test("device screen keeps stale data during a network interruption and recovers", async ({ page, context, request }) => {
    await page.clock.install();
    await page.goto("/devices.html");
    await expect(page.locator("#device-list")).toContainText("GATE_01");
    await expect(page.locator("#device-offline")).toHaveText("1");

    const heartbeat = await request.post("/api/v1/devices/heartbeat", {
        headers: { "X-Device-Key": process.env.BROWSER_TEST_DEVICE_KEY },
        data: { device_id: "GATE_01", reader_mode: "MOCK" }
    });
    await expect(heartbeat).toBeOK();
    await page.clock.fastForward(5000);
    await expect(page.locator("#device-online")).toHaveText("1");

    await context.setOffline(true);
    await page.clock.fastForward(5000);
    await expect(page.locator("#page-status")).toContainText("Gösterilen bilgiler eski");
    await expect(page.locator("#device-list")).toHaveClass(/stale-data/);
    await expect(page.locator("#device-list")).toContainText("GATE_01");
    await expect(page.locator("#device-online")).toHaveText("1");

    await context.setOffline(false);
    await page.clock.fastForward(5000);
    await expect(page.locator("#page-status")).toHaveText("Cihaz bilgileri güncellendi.");
    await expect(page.locator("#device-list")).not.toHaveClass(/stale-data/);
});

test("history shows all gate decisions and multi-tag details, with decision and date filters", async ({ page, request }) => {
    const headers = { "X-Device-Key": process.env.BROWSER_TEST_DEVICE_KEY };
    const device_id = "GATE_01";
    const borrowedTag = "E20000000000000000000001";
    const availableTag = "E20000000000000000000003";
    const unknownTag = "000000DEAD";
    const eventIds = {};
    const observations = [
        ["ALLOW", [borrowedTag], "2026-01-01T09:00:00Z"],
        ["DENY", [borrowedTag, availableTag], "2026-01-01T10:00:00Z"],
        ["REVIEW", [unknownTag], "2026-01-02T09:00:00Z"],
        ["ERROR", [availableTag], "2026-01-02T10:00:00Z"]
    ];
    for (const [decision, rfid_tags, observed_at] of observations) {
        const event_id = randomUUID();
        eventIds[decision] = event_id;
        let results = [];
        if (decision !== "ERROR") {
            const verify = await request.post("/api/v1/gate/verify", {
                headers, data: { device_id, request_id: event_id, rfid_tags }
            });
            await expect(verify).toBeOK();
            const verification = await verify.json();
            expect(verification.decision).toBe(decision);
            results = verification.results;
        }
        const data = {
            event_id, device_id, rfid_tags, decision, observed_at, results,
            reason: decision === "ERROR" ? "API_UNAVAILABLE" : null
        };
        const saved = await request.post("/api/v1/gate/events", { headers, data });
        expect(saved.status()).toBe(201);
        if (decision === "DENY") {
            const duplicate = await request.post("/api/v1/gate/events", { headers, data });
            expect(duplicate.status()).toBe(200);
            expect(await duplicate.json()).toEqual({ saved: true, duplicate: true });
        }
    }

    await page.goto("/events.html");
    await expect(page.locator("#event-count")).toHaveText("4 olay bulundu.");
    for (const [decision] of observations) {
        await expect(page.locator(`#${decision.toLowerCase()}-count`)).toHaveText("1");
    }
    await expect(page.locator("#event-list")).toContainText("API bağlantısı kurulamadı");
    const detailsButton = page.getByRole("button", { name: "Olay ayrıntıları: " + eventIds.DENY });
    await detailsButton.click();
    const details = page.locator("#" + await detailsButton.getAttribute("aria-controls"));
    await expect(details).toBeVisible();
    await expect(details.locator(".tag-result")).toHaveCount(2);
    await expect(details).toContainText("EPC: " + borrowedTag);
    await expect(details).toContainText("EPC: " + availableTag);

    await page.locator("#decision-filter").selectOption("DENY");
    await page.locator("#filter-button").click();
    await expect(page.locator("#event-count")).toHaveText("1 olay bulundu.");
    await expect(detailsButton).toBeVisible();

    await page.locator("#clear-filters").click();
    await expect(page.locator("#event-count")).toHaveText("4 olay bulundu.");
    for (const bound of ["from", "to"]) {
        await page.locator(`#${bound}-day`).selectOption("2");
        await page.locator(`#${bound}-month`).selectOption("1");
        await page.locator(`#${bound}-year`).fill("2026");
    }
    await page.locator("#filter-button").click();
    await expect(page.locator("#event-count")).toHaveText("2 olay bulundu.");
    await expect(page.locator("#review-count")).toHaveText("1");
    await expect(page.locator("#error-count")).toHaveText("1");
    await expect(page.locator("#deny-count")).toHaveText("0");
});

test("mock mode is explicit, stays in the tab and can switch back to live", async ({ page }) => {
    const apiRequests = [];
    page.on("request", request => {
        if (new URL(request.url()).pathname.startsWith("/api/v1/")) {
            apiRequests.push(request.url());
        }
    });
    await page.goto("/?mode=mock");
    await expect(page.locator("#page-status")).toContainText("Geliştirme modu");
    await page.getByRole("link", { name: "Kitaplar", exact: true }).click();
    await expect(page.locator("#page-status")).toContainText("Geliştirme modu");
    await page.locator("#book-list tr").filter({ hasText: "BK0002" })
        .getByRole("link", { name: "RFID Düzenle" }).click();
    await expect(page.locator("#rfid-copy-result")).toContainText("BK0002");
    expect(apiRequests).toEqual([]);

    await page.goto("/?mode=live");
    await expect(page.locator("#page-status")).toContainText("Gerçek API modu");
    expect(apiRequests.some(url => new URL(url).pathname === "/api/v1/dashboard")).toBe(true);
});
