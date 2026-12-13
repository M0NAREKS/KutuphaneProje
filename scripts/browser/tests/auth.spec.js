const { randomUUID } = require("node:crypto");
const { expect, test } = require("@playwright/test");

const username = "browser-staff";

async function login(page, password = process.env.BROWSER_TEST_STAFF_PASSWORD) {
    await page.getByLabel("Kullanıcı adı").fill(username);
    await page.getByLabel("Parola", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Giriş yap" }).click();
}

test("staff signs in over HTTPS, resumes a deep link, saves with CSRF and signs out", async ({ page, context }) => {
    await page.goto("/rfid.html?barcode=BK0001");
    await expect(page).toHaveURL(/\/login\.html\?next=/);
    await expect(page.getByRole("heading", { name: "Görevli girişi" })).toBeVisible();

    await login(page, "invalid test password");
    await expect(page.getByRole("status")).toHaveText("Kullanıcı adı veya parola hatalı.");
    await expect(page.getByLabel("Parola", { exact: true })).toHaveValue("");
    await login(page);

    await expect(page).toHaveURL(/\/rfid\.html\?barcode=BK0001$/);
    await expect(page.locator("#rfid-copy-result")).toContainText("BK0001");
    const cookie = (await context.cookies()).find(cookie => cookie.name === "__Host-library_staff");
    expect(cookie).toMatchObject({ secure: true, httpOnly: true, sameSite: "Strict", path: "/" });
    expect(await page.evaluate(() => document.cookie)).not.toContain(cookie.name);

    await page.getByRole("link", { name: "Kitaplar", exact: true }).click();
    const title = `Secure book ${randomUUID()}`;
    await page.locator("#book-title").fill(title);
    await page.locator("#book-author").fill("Staff test");
    const save = page.waitForResponse(response =>
        response.url().endsWith("/api/v1/books") && response.request().method() === "POST"
    );
    await page.locator("#save-book").click();
    const saved = await save;
    expect(saved.status()).toBe(201);
    expect((await saved.request().allHeaders())["x-csrf-token"]).toBeTruthy();
    await expect(page.locator("#form-message")).toContainText("Kitap kaydı oluşturuldu");

    await page.getByRole("button", { name: "Oturumu kapat" }).click();
    await expect(page).toHaveURL(/\/login\.html$/);
    expect((await context.cookies()).some(cookie => cookie.name === "__Host-library_staff")).toBe(false);
    expect((await context.request.get("/api/v1/books")).status()).toBe(401);
});

test("a form-only screen requires a session and a lost session redirects to login", async ({ page, context }) => {
    await page.goto("/loans.html");
    await expect(page).toHaveURL(/\/login\.html\?next=%2Floans\.html$/);
    await login(page);
    await expect(page).toHaveURL(/\/loans\.html$/);

    await context.clearCookies();
    await page.locator("#member-card").fill("MEM0001");
    await page.locator("#member-card").press("Enter");
    await expect(page).toHaveURL(/\/login\.html\?next=%2Floans\.html$/);
});

test("login ignores a redirect to a different origin", async ({ page }) => {
    await page.goto("/login.html?next=%2F%2Fexample.invalid%2F");
    await login(page);
    await expect(page).toHaveURL("https://127.0.0.1:8766/");
    await expect(page.locator("#total-copies")).toHaveText("4");
});

test("staff sign-out becomes available after a transient session status failure", async ({ page }) => {
    await page.clock.install();
    await page.goto("/login.html");
    const loginButton = page.getByRole("button", { name: "Giriş yap" });
    await expect(loginButton).toBeEnabled();
    let signalSessionFailure;
    const sessionFailed = new Promise(resolve => { signalSessionFailure = resolve; });
    await page.route("**/api/v1/auth/session", async route => {
        await route.abort();
        signalSessionFailure();
    }, { times: 1 });

    await login(page);
    await sessionFailed;
    await expect(page.locator("#total-copies")).toHaveText("4");
    await page.clock.fastForward(5000);
    await expect(page.getByRole("button", { name: "Oturumu kapat" })).toBeVisible();
});
