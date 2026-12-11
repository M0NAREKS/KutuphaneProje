import { getStaffSession, logoutStaff, requireStaffLogin, USE_MOCK } from "./api.js";

if (!USE_MOCK) {
    const sidebar = document.querySelector(".sidebar");

    const controls = document.createElement("div");
    controls.className = "staff-session";
    controls.hidden = true;

    const logout = document.createElement("button");
    logout.type = "button";
    logout.className = "btn-secondary";
    logout.textContent = "Oturumu kapat";

    const status = document.createElement("p");
    status.setAttribute("role", "status");
    controls.append(logout, status);
    sidebar.append(controls);

    let retry;
    async function checkSession(refresh = false) {
        clearTimeout(retry);
        try {
            const session = await getStaffSession({ refresh });
            if (session.mode === "secure") {
                if (session.authenticated) {
                    controls.hidden = false;
                } else {
                    requireStaffLogin();
                }
            }
        } catch (error) {
            // Panel okunabiliyorsa geçici sorgu hatası oturum kapatma erişimini kalıcı olarak gizlememeli.
            if (error.status === 0 || error.status >= 500) {
                retry = setTimeout(checkSession, 5000);
            }
        }
    }

    logout.addEventListener("click", async () => {
        if (logout.disabled) {
            return;
        }
        logout.disabled = true;
        status.textContent = "";

        try {
            const session = await getStaffSession({ refresh: true });
            if (session.authenticated) {
                await logoutStaff(session.csrf_token);
            }
            window.location.replace("/login.html");
        } catch (error) {
            if (error.status === 401) {
                window.location.replace("/login.html");
            } else {
                status.textContent = "Oturum kapatılamadı. " + error.message;
                logout.disabled = false;
            }
        }
    });

    // Geri tuşu veya sekmeye dönüş, kapatılmış oturumu yeniden kullanmamalı.
    window.addEventListener("pageshow", event => {
        if (event.persisted && !controls.hidden) {
            checkSession(true);
        }
    });
    document.addEventListener("visibilitychange", () => {
        if (!document.hidden && !controls.hidden) {
            checkSession(true);
        }
    });

    checkSession();
}
