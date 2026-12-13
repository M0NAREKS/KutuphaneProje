import { getStaffSession, loginStaff } from "./api.js";

const STAFF_PAGES = new Set([
    "/", "/index.html", "/books.html", "/members.html", "/loans.html",
    "/returns.html", "/rfid.html", "/devices.html", "/events.html"
]);

function nextPage() {
    const next = new URLSearchParams(window.location.search).get("next");
    if (next) {
        try {
            const url = new URL(next, window.location.origin);
            if (url.origin === window.location.origin && STAFF_PAGES.has(url.pathname)) {
                return url.pathname + url.search;
            }
        } catch {
            // Geçersiz hedefte ana paneli aç.
        }
    }
    return "/";
}

const form = document.getElementById("staff-login-form");
const button = document.getElementById("staff-login");
const username = document.getElementById("staff-username");
const password = document.getElementById("staff-password");
const status = document.getElementById("staff-login-status");

form.addEventListener("submit", async event => {
    event.preventDefault();
    if (button.disabled) {
        return;
    }
    if (!username.value.trim()) {
        status.textContent = "Kullanıcı adı giriniz.";
        username.focus();
        return;
    }

    button.disabled = true;
    status.textContent = "Giriş yapılıyor…";
    try {
        const session = await loginStaff(username.value.trim(), password.value);
        if (!session.authenticated) {
            throw new Error("Oturum açılamadı.");
        }
        password.value = "";
        window.location.replace(nextPage());
    } catch (error) {
        password.value = "";
        status.textContent = error.status === 401
            ? "Kullanıcı adı veya parola hatalı."
            : error.message;
        button.disabled = false;
        password.focus();
    }
});

try {
    const session = await getStaffSession();
    if (session.mode === "development" || session.authenticated) {
        window.location.replace(nextPage());
    } else {
        button.disabled = false;
    }
} catch (error) {
    status.textContent = error.message;
    button.disabled = false;
}
