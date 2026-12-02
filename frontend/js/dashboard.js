
import {
    USE_MOCK,
    getDashboard,
    listDevices,
    listEvents
} from "./api.js";

// HTML elemanının içeriğini değiştirme

function setText(id, value) {
    document.getElementById(id).textContent = value;
}

// İstatistikleri ekrana yazdırma

function renderDashboard(data) {

    setText("total-copies", data.total_copies);
    setText("active-loans", data.active_loans);
    setText("active-members", data.active_members);
    setText("denied-events", data.denied_events);
    setText("online-devices", data.online_devices);
    setText("total-devices", data.total_devices);
}

// Cihaz durumunu gösterme

function renderDevices(devices) {

    const container = document.getElementById("device-status");

    container.replaceChildren();

    if (devices.length === 0) {
        container.textContent = "Kayıtlı cihaz bulunamadı.";
        return;
    }

    devices.forEach(device => {

        const item = document.createElement("div");

        item.textContent =
            device.id + " — " +
            (device.is_online ? "Çevrimiçi" : "Çevrimdışı");

        item.className =
            device.is_online ? "status-success" : "status-danger";

        container.appendChild(item);
    });
}

// RFID kararlarının Türkçe karşılıkları

const decisions = {
    ALLOW: "Onaylandı",
    DENY: "Reddedildi",
    REVIEW: "Manuel kontrol",
    ERROR: "Sistem hatası"
};

// RFID olaylarını tabloya ekleme

function renderEvents(events) {

    const table = document.getElementById("event-list");

    table.replaceChildren();

    if (events.length === 0) {

        const row = table.insertRow();
        const cell = row.insertCell();

        cell.colSpan = 3;
        cell.textContent = "Henüz RFID olayı bulunmuyor.";

        return;
    }

    events.forEach(event => {

        const row = table.insertRow();

        const time = row.insertCell();
        const book = row.insertCell();
        const decision = row.insertCell();

        time.textContent = new Date(
            event.observed_at
        ).toLocaleTimeString("tr-TR");

        book.textContent =
            (event.results ?? [])
                .map(result => result.book_title)
                .filter(Boolean)
                .join(", ")
            || (event.rfid_tags ?? []).join(", ")
            || "—";

        decision.textContent =
            decisions[event.decision] || "Bilinmeyen karar";

        if (event.decision === "ALLOW") {
            decision.className = "status-success";
        } else if (event.decision === "DENY") {
            decision.className = "status-danger";
        } else {
            decision.className = "status-warning";
        }
    });
}

// Bütün ana panel verilerini yükleme

async function loadDashboard() {

    try {

        const dashboard = await getDashboard();
        const devices = await listDevices();
        const events = await listEvents();

        renderDashboard(dashboard);
        renderDevices(devices);
        renderEvents(events);

        setText(
            "page-status",
            USE_MOCK
                ? "Geliştirme modu — Örnek veriler"
                : "Veriler güncellendi."
        );

    } catch (error) {

        setText(
            "page-status",
            "Veriler güncellenemedi. " +
            "Varsa önceki bilgiler güncel olmayabilir. " +
            error.message
        );

        console.error(error);

    } finally {

        // Önceki işlem bittikten 5 saniye sonra yenile
        setTimeout(loadDashboard, 5000);
    }
}

// Sayfa açıldığında çalıştır

loadDashboard();
