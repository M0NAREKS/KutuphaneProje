
import {
    USE_MOCK,
    getDashboard,
    listDevices,
    listEvents
} from "./api.js";

import {
    setText,
    formatDate,
    decisions,
    decisionClasses,
    addCell
} from "./app.js";

// HTML elemanlarını seçme

const pageStatus =
    document.getElementById("page-status");

const deviceContainer =
    document.getElementById("device-status");

const eventList =
    document.getElementById("event-list");

// Daha önce veri alınıp alınmadığını tutma

let hasData = false;

// İstatistikleri ekrana yazdırma

function renderDashboard(data) {

    setText(
        "total-copies",
        data.total_copies
    );

    setText(
        "active-loans",
        data.active_loans
    );

    setText(
        "active-members",
        data.active_members
    );

    setText(
        "denied-events",
        data.denied_events
    );

    setText(
        "online-devices",
        data.online_devices
    );

    setText(
        "total-devices",
        data.total_devices
    );
}

// Cihaz durumunu gösterme

function renderDevices(devices) {

    deviceContainer.replaceChildren();

    // Boş cihaz listesi

    if (devices.length === 0) {

        deviceContainer.textContent =
            "Kayıtlı cihaz bulunamadı.";

        return;
    }

    devices.forEach(device => {

        const item = document.createElement("div");

        // Bağlantı durumunu sunucudan al

        let status = "Bilinmiyor";

        let statusClass = "status-warning";

        if (device.is_online === true) {

            status = "Çevrimiçi";

            statusClass = "status-success";

        } else if (device.is_online === false) {

            status = "Çevrimdışı";

            statusClass = "status-danger";
        }

        item.textContent =
            device.id + " — " + status;

        item.className = statusClass;

        deviceContainer.appendChild(item);
    });
}

// RFID olayındaki kitap isimlerini hazırlama

function getEventBooks(event) {

    const results = Array.isArray(event.results)
        ? event.results
        : [];

    const tags = Array.isArray(event.rfid_tags)
        ? event.rfid_tags
        : [];

    // Etiket sonuçlarındaki kitapları al

    const books = results.map(result => {

        if (result?.book_title) {

            return result.book_title;
        }

        if (result?.decision === "REVIEW") {

            return "Tanımsız etiket";
        }

        return result?.rfid_epc ?? null;

    }).filter(Boolean);

    if (books.length > 0) {

        return books.join(", ");
    }

    // Sistem hatalarında sonuç bulunmayabilir

    if (event.decision === "ERROR") {

        return tags.length > 0

            ? tags.join(", ")

            : "Kitap bilgisi alınamadı";
    }

    return tags.join(", ") || "—";
}

// Tablo durum mesajı oluşturma

function showEventMessage(message) {

    eventList.replaceChildren();

    const row = eventList.insertRow();

    const cell = row.insertCell();

    cell.colSpan = 3;

    cell.textContent = message;
}

// RFID olaylarını tabloya ekleme

function renderEvents(events) {

    eventList.replaceChildren();

    // Boş olay listesi

    if (events.length === 0) {

        showEventMessage(
            "Henüz RFID olayı bulunmuyor."
        );

        return;
    }

    events.forEach(event => {

        const row = eventList.insertRow();

        // Olay tarihi ve saati

        addCell(
            row,
            formatDate(event.observed_at)
        );

        // Kitap bilgileri

        addCell(
            row,
            getEventBooks(event)
        );

        // Backend tarafından verilen karar

        const decision = addCell(

            row,

            decisions[event.decision] ??
            "Bilinmeyen karar"
        );

        // Ortak karar renklerini kullan

        decision.className =
            decisionClasses[event.decision] ??
            "status-neutral";
    });
}

// Ana panel verilerinin biçimini kontrol etme

function validateDashboard(data) {

    const fields = [
        "total_copies",
        "active_loans",
        "active_members",
        "denied_events",
        "online_devices",
        "total_devices"
    ];

    if (
        !data ||
        typeof data !== "object" ||
        Array.isArray(data)
    ) {

        throw new Error(
            "Geçersiz ana panel verisi."
        );
    }

    const valid = fields.every(field =>

        Number.isInteger(data[field]) &&
        data[field] >= 0
    );

    if (!valid) {

        throw new Error(
            "Ana panel istatistikleri geçersiz."
        );
    }
}

// Bütün ana panel verilerini yükleme

async function loadDashboard() {

    try {

        // Ana panel istatistikleri

        const dashboard = await getDashboard();

        // Cihaz listesi

        const devices = await listDevices();

        // Son beş RFID olayı

        const events = await listEvents({
            limit: 5
        });

        // API yanıtlarını kontrol et

        validateDashboard(dashboard);

        if (!Array.isArray(devices)) {

            throw new Error(
                "Geçersiz cihaz listesi."
            );
        }

        if (!Array.isArray(events)) {

            throw new Error(
                "Geçersiz RFID olay listesi."
            );
        }

        // Verileri ekrana yazdır

        renderDashboard(dashboard);

        renderDevices(devices);

        renderEvents(events);

        hasData = true;

        // Eski veri işaretlerini kaldır

        deviceContainer.classList.remove(
            "stale-data"
        );

        eventList.classList.remove(
            "stale-data"
        );

        // Başarılı güncelleme mesajı

        pageStatus.className =
            "status-success";

        const mode = USE_MOCK

            ? "Geliştirme modu — Örnek veriler"

            : "Gerçek API modu";

        pageStatus.textContent =

            mode +

            " | Son güncelleme: " +

            formatDate(new Date());

    } catch (error) {

        pageStatus.className =
            "status-danger";

        // Önceden veri alınmışsa eski veriyi koru

        if (hasData) {

            pageStatus.textContent =

                "Veriler güncellenemedi. " +

                "Gösterilen bilgiler eski olabilir. " +

                error.message;

            deviceContainer.classList.add(
                "stale-data"
            );

            eventList.classList.add(
                "stale-data"
            );

        } else {

            // İlk bağlantıda hata oluştuysa

            pageStatus.textContent =

                "Ana panel verileri alınamadı: " +

                error.message;

            renderDashboard({

                total_copies: "—",

                active_loans: "—",

                active_members: "—",

                denied_events: "—",

                online_devices: "—",

                total_devices: "—"
            });

            deviceContainer.textContent =
                "Cihaz bilgileri alınamadı.";

            showEventMessage(
                "RFID olayları alınamadı."
            );
        }

        console.error(error);

    } finally {

        // Önceki istek tamamlandıktan sonra
        // 5 saniye bekle ve yeniden sorgula

        setTimeout(loadDashboard, 5000);
    }
}

// Sayfa açıldığında çalıştır

pageStatus.textContent =
    "Ana panel verileri yükleniyor...";

loadDashboard();
