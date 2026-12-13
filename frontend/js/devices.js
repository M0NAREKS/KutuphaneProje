
import {
    USE_MOCK,
    listDevices,
    listDeviceHealth
} from "./api.js";

import {
    formatDate
} from "./app.js";

// HTML elemanlarını seçme

const deviceTotal =
    document.getElementById("device-total");

const deviceOnline =
    document.getElementById("device-online");

const deviceOffline =
    document.getElementById("device-offline");

const deviceList =
    document.getElementById("device-list");

const updateTime =
    document.getElementById("device-update-time");

const pageStatus =
    document.getElementById("page-status");

// Daha önce veri alınıp alınmadığını tutma

let hasData = false;

const healthLabels = new Map([
    ["healthy", "Sağlıklı"],
    ["degraded", "Kısıtlı"],
    ["disconnected", "Bağlantı yok"],
    ["unavailable", "Kullanılamıyor"]
]);
const formatHealth = value => healthLabels.get(value) ?? "Bilinmiyor";

// Cihaz istatistiklerini hesaplama

function renderStatistics(devices) {

    const total = devices.length;

    const online = devices.filter(
        device => device.is_online === true
    ).length;

    const offline = devices.filter(
        device => device.is_online === false
    ).length;

    deviceTotal.textContent = total;
    deviceOnline.textContent = online;
    deviceOffline.textContent = offline;
}

// Cihaz bilgisi oluşturma

function createDetail(label, value) {

    const row = document.createElement("div");

    row.className = "device-detail";

    const labelElement =
        document.createElement("span");

    labelElement.textContent = label;

    labelElement.className = "detail-label";

    const valueElement =
        document.createElement("strong");

    valueElement.textContent = value ?? "—";

    row.append(labelElement, valueElement);

    return row;
}

// Okuyucu modunu API sözleşmesine uygun gösterme

function formatReaderMode(mode) {

    if (mode === "MOCK") {

        return "Mock — Test modu";
    }

    if (mode === "REAL") {

        return "Real — Gerçek okuyucu modu";
    }

    return "Bilinmeyen okuyucu modu";
}

// Cihaz kartlarını oluşturma

function renderDevices(devices, healthByDevice) {

    deviceList.replaceChildren();

    if (devices.length === 0) {

        deviceList.textContent =
            "Kayıtlı cihaz bulunamadı.";

        return;
    }

    devices.forEach(device => {

        const card = document.createElement("article");

        card.className = "device-card";

        // Cihaz başlığı

        const header = document.createElement("div");

        header.className = "device-header";

        const identity = document.createElement("div");

        const title = document.createElement("h3");

        title.textContent = device.id;

        const name = document.createElement("p");

        name.textContent = device.name;

        identity.append(title, name);

        // Bağlantı durumu sunucudan alınır

        const status = document.createElement("span");

        status.className = "device-badge";

        if (device.is_online === true) {

            status.textContent = "● Çevrimiçi";
            status.classList.add("device-online");

        } else if (device.is_online === false) {

            status.textContent = "● Çevrimdışı";
            status.classList.add("device-offline");

        } else {

            status.textContent = "● Bilinmiyor";
            status.classList.add("status-warning");
        }

        header.append(identity, status);

        card.appendChild(header);

        // Okuyucu modu

        card.appendChild(
            createDetail(
                "Okuyucu modu",
                formatReaderMode(device.reader_mode)
            )
        );

        const operational = healthByDevice.get(device.id);
        card.appendChild(createDetail("Operasyon durumu", formatHealth(operational?.state)));
        const health = operational?.health;
        if (health) {
            card.append(
                createDetail("RFID okuyucu", formatHealth(health.reader)),
                createDetail(health.output_mode === "mock" ? "GPIO (simülasyon)" : "GPIO", formatHealth(health.gpio)),
                createDetail("Sunucu bağlantısı", formatHealth(health.backend)),
                createDetail("Heartbeat", formatHealth(health.heartbeat)),
                createDetail("Olay kuyruğu", formatHealth(health.queue)),
                createDetail("Kuyrukta bekleyen / başarısız",
                    `${health.pending ?? "—"} / ${health.failed ?? "—"}`)
            );
        }

        // Son bağlantı tarihi

        card.appendChild(
            createDetail(
                "Son bağlantı",
                formatDate(
                    device.last_seen_at,
                    "Henüz bağlantı kurulmadı"
                )
            )
        );

        deviceList.appendChild(card);
    });
}

// Cihaz bilgilerini API'den alma

async function loadDevices() {

    try {

        const [devices, operational] = await Promise.all([
            listDevices(),
            listDeviceHealth().catch(() => [])
        ]);

        if (!Array.isArray(devices)) {

            throw new Error(
                "Geçersiz cihaz listesi."
            );
        }

        renderStatistics(devices);
        renderDevices(devices, new Map((Array.isArray(operational) ? operational : []).map(item => [item.id, item])));

        hasData = true;

        deviceList.classList.remove("stale-data");

        pageStatus.className = "status-success";

        const statusMessage = USE_MOCK
            ? "Geliştirme modu — Örnek cihaz verileri"
            : "Cihaz bilgileri güncellendi.";
        if (pageStatus.textContent !== statusMessage) {
            pageStatus.textContent = statusMessage;
        }

        // Son başarılı API sorgusunun zamanı

        updateTime.textContent =
            "Son başarılı güncelleme: " +
            formatDate(new Date());

    } catch (error) {

        pageStatus.className = "status-danger";

        if (hasData) {

            pageStatus.textContent =
                "Bağlantı hatası — Gösterilen bilgiler eski. " +
                error.message;

            deviceList.classList.add("stale-data");

        } else {

            pageStatus.textContent =
                "Cihaz bilgileri alınamadı: " +
                error.message;

            deviceList.textContent =
                "Cihaz verisi bulunmuyor.";
        }

        console.error(error);

    } finally {

        // Önceki istek tamamlandıktan sonra
        // 5 saniye bekle ve yeniden sorgula

        setTimeout(loadDevices, 5000);
    }
}

// Sayfa açıldığında cihazları yükle

loadDevices();
