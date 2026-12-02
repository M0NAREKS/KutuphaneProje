
import { USE_MOCK, listEvents } from "./api.js";
import {
    formatDate,
    decisions,
    decisionClasses,
    reasons,
    addCell
} from "./app.js";

// HTML elemanlarını seçme

const eventList = document.getElementById("event-list");
const eventCount = document.getElementById("event-count");
const updateTime = document.getElementById("event-update-time");
const pageStatus = document.getElementById("page-status");
const filterForm = document.getElementById("event-filter-form");
const decisionInput = document.getElementById("decision-filter");
const filterButton = document.getElementById("filter-button");
const clearButton = document.getElementById("clear-filters");
const filterMessage = document.getElementById("filter-message");

// Sayfanın çalışma durumu

let busy = false;
let hasData = false;
let timer = null;
let lastSignature = null;

let activeFilters = {
    limit: 50
};

// Türkçe ay isimleri

const months = [
    "Ocak",
    "Şubat",
    "Mart",
    "Nisan",
    "Mayıs",
    "Haziran",
    "Temmuz",
    "Ağustos",
    "Eylül",
    "Ekim",
    "Kasım",
    "Aralık"
];

// Açılır seçim kutularını doldurma

function fillSelect(id, values, placeholder) {

    const select = document.getElementById(id);

    select.replaceChildren();

    const emptyOption = document.createElement("option");

    emptyOption.value = "";
    emptyOption.textContent = placeholder;

    select.appendChild(emptyOption);

    values.forEach(item => {

        const option = document.createElement("option");

        option.value = item.value;
        option.textContent = item.label;

        select.appendChild(option);
    });
}

// Sayısal seçenekler oluşturma

function numberOptions(start, end) {

    const options = [];

    for (let i = start; i <= end; i++) {

        options.push({
            value: i,
            label: String(i).padStart(2, "0")
        });
    }

    return options;
}

// Tarih ve saat kutularını hazırlama

function initializeDateFilters() {

    ["from", "to"].forEach(prefix => {

        fillSelect(
            prefix + "-day",
            numberOptions(1, 31),
            "Gün"
        );

        fillSelect(
            prefix + "-month",
            months.map((month, index) => ({
                value: index + 1,
                label: month
            })),
            "Ay"
        );

        fillSelect(
            prefix + "-hour",
            numberOptions(0, 23),
            "Saat"
        );

        fillSelect(
            prefix + "-minute",
            numberOptions(0, 59),
            "Dakika"
        );
    });
}

// Seçilen tarih ve saati birleştirme

function readDateFilter(prefix, isEnd = false) {

    const day = document.getElementById(
        prefix + "-day"
    ).value;

    const month = document.getElementById(
        prefix + "-month"
    ).value;

    const year = document.getElementById(
        prefix + "-year"
    ).value;

    const hour = document.getElementById(
        prefix + "-hour"
    ).value;

    const minute = document.getElementById(
        prefix + "-minute"
    ).value;

    // Alanlar boşsa tarih filtresi uygulama

    if (!day && !month && !year && !hour && !minute) {
        return null;
    }

    const label = isEnd ? "Bitiş" : "Başlangıç";

    // Eksik tarih kontrolü

    if (!day || !month || !year) {

        throw new Error(
            label + " için gün, ay ve yıl seçiniz."
        );
    }

    // Yıl kontrolü

    if (
        !Number.isInteger(Number(year)) ||
        Number(year) < 2000 ||
        Number(year) > 2100
    ) {
        throw new Error("Geçerli bir yıl giriniz.");
    }

    // Eksik saat kontrolü

    if (
        (hour !== "" && minute === "") ||
        (hour === "" && minute !== "")
    ) {

        throw new Error(
            label + " için saat ve dakikayı birlikte seçiniz."
        );
    }

    // Saat seçilmediyse günün tamamını dikkate al

    const selectedHour = hour === ""
        ? (isEnd ? 23 : 0)
        : Number(hour);

    const selectedMinute = minute === ""
        ? (isEnd ? 59 : 0)
        : Number(minute);

    const date = new Date(
        Number(year),
        Number(month) - 1,
        Number(day),
        selectedHour,
        selectedMinute,
        isEnd ? 59 : 0,
        isEnd ? 999 : 0
    );

    // Geçersiz tarihleri engelle

    if (
        date.getFullYear() !== Number(year) ||
        date.getMonth() !== Number(month) - 1 ||
        date.getDate() !== Number(day)
    ) {

        throw new Error(
            label + " tarihi geçersiz."
        );
    }

    return date;
}

// İstatistikleri güncelleme

function renderStatistics(events) {

    const counters = {
        ALLOW: "allow-count",
        DENY: "deny-count",
        REVIEW: "review-count",
        ERROR: "error-count"
    };

    Object.entries(counters).forEach(
        ([decision, id]) => {

            const count = events.filter(
                event => event.decision === decision
            ).length;

            document.getElementById(id)
                .textContent = count;
        }
    );
}

// Olay ayrıntısı için metin oluşturma

function addDetail(container, label, value) {

    const paragraph = document.createElement("p");

    paragraph.textContent =
        label + ": " + (value ?? "—");

    container.appendChild(paragraph);
}

// Çoklu RFID etiketi ayrıntıları

function createEventDetails(event) {

    const details = document.createElement("details");

    details.className = "event-details";
    details.dataset.eventId = event.event_id;

    const summary = document.createElement("summary");

    summary.textContent = "Ayrıntılar";

    details.appendChild(summary);

    addDetail(
        details,
        "Olay ID",
        event.event_id
    );

    addDetail(
        details,
        "Gözlem zamanı",
        formatDate(event.observed_at)
    );

    addDetail(
        details,
        "Sunucu kayıt zamanı",
        formatDate(event.received_at)
    );

    const tags = Array.isArray(event.rfid_tags)
        ? event.rfid_tags
        : [];

    addDetail(
        details,
        "Etiket sayısı",
        tags.length
    );

    const results = Array.isArray(event.results)
        ? event.results
        : [];

    if (results.length === 0) {

        addDetail(
            details,
            "Etiket sonucu",
            "Ayrıntılı sonuç bulunmuyor."
        );

        return details;
    }

    results.forEach((result, index) => {

        const item = document.createElement("div");

        item.className = "tag-result";

        const title = document.createElement("strong");

        title.textContent = "Etiket " + (index + 1);

        item.appendChild(title);

        addDetail(
            item,
            "EPC",
            result?.rfid_epc
        );

        addDetail(
            item,
            "Kitap",
            result?.book_title
        );

        addDetail(
            item,
            "Karar",
            decisions[result?.decision] ??
            result?.decision
        );

        addDetail(
            item,
            "Gerekçe",
            reasons[result?.reason] ??
            result?.reason
        );

        // Etiket ayrıntılarını ekrana ekle

        details.appendChild(item);
    });

    return details;
}

// RFID olaylarını tabloya yazdırma

function renderEvents(events) {

    // Açık ayrıntıları yenileme sırasında koru

    const opened = new Set(
        Array.from(
            eventList.querySelectorAll("details[open]")
        ).map(item => item.dataset.eventId)
    );

    eventList.replaceChildren();

    eventCount.textContent =
        events.length + " olay bulundu.";

    // Boş liste kontrolü

    if (events.length === 0) {

        const row = eventList.insertRow();
        const cell = row.insertCell();

        cell.colSpan = 7;

        cell.textContent =
            "Filtrelere uygun RFID olayı bulunamadı.";

        return;
    }

    events.forEach(event => {

        const row = eventList.insertRow();

        const tags = Array.isArray(event.rfid_tags)
            ? event.rfid_tags
            : [];

        const results = Array.isArray(event.results)
            ? event.results
            : [];

        const books = results
            .map(result => result?.book_title)
            .filter(Boolean)
            .join(", ");

        // Tarih

        addCell(
            row,
            formatDate(event.observed_at)
        );

        // Cihaz

        addCell(row, event.device_id);

        // RFID EPC

        const epcCell = addCell(
            row,
            tags.join("\n") || "—"
        );

        epcCell.className = "epc-cell";

        // Kitap adı

        addCell(
            row,
            books ||
            (event.decision === "REVIEW"
                ? "Tanımsız etiket"
                : "—")
        );

        // Karar

        const decisionCell = addCell(
            row,
            decisions[event.decision] ??
            event.decision
        );

        decisionCell.className =
            decisionClasses[event.decision] ??
            "status-neutral";

        // Gerekçe

        addCell(
            row,
            reasons[event.reason] ??
            event.reason
        );

        // Olay ayrıntıları

        const detailCell = row.insertCell();

        const details = createEventDetails(event);

        details.open = opened.has(
            String(event.event_id)
        );

        detailCell.appendChild(details);
    });
}

// Olayları API'den alma

async function loadEvents() {

    // Çakışan istekleri engelle

    if (busy) {
        return;
    }

    clearTimeout(timer);

    busy = true;

    filterButton.disabled = true;
    clearButton.disabled = true;

    try {

        const events =
            await listEvents(activeFilters);

        if (!Array.isArray(events)) {
            throw new Error("Geçersiz olay listesi.");
        }

        // Veri değişmemişse tabloyu tekrar oluşturma

        const signature = JSON.stringify(events);

        if (signature !== lastSignature) {

            renderStatistics(events);
            renderEvents(events);

            lastSignature = signature;
        }

        hasData = true;

        eventList.classList.remove("stale-data");

        pageStatus.className = "status-success";

        pageStatus.textContent = USE_MOCK
            ? "Geliştirme modu — Örnek RFID olayları"
            : "Olaylar güncellendi.";

        updateTime.textContent =
            "Son başarılı güncelleme: " +
            new Date().toLocaleString("tr-TR", {
                hour12: false
            });

    } catch (error) {

        pageStatus.className = "status-danger";

        pageStatus.textContent = hasData
            ? "Bağlantı hatası — Gösterilen veriler eski. " +
              error.message
            : "RFID olayları alınamadı: " +
              error.message;

        if (hasData) {

            eventList.classList.add("stale-data");

        } else {

            eventList.replaceChildren();

            const row = eventList.insertRow();
            const cell = row.insertCell();

            cell.colSpan = 7;
            cell.textContent = "Veri alınamadı.";
        }

        console.error(error);

    } finally {

        busy = false;

        filterButton.disabled = false;
        clearButton.disabled = false;

        // Önceki istekten sonra 5 saniye bekle

        timer = setTimeout(loadEvents, 5000);
    }
}

// Tarih ve karar filtrelerini uygulama

filterForm.addEventListener("submit", event => {

    event.preventDefault();

    if (busy) {
        return;
    }

    filterMessage.textContent = "";
    filterMessage.className = "";

    try {

        const from = readDateFilter("from");

        const to = readDateFilter("to", true);

        // Tarih aralığı kontrolü

        if (from && to && from > to) {

            throw new Error(
                "Başlangıç tarihi bitiş tarihinden sonra olamaz."
            );
        }

        // API filtrelerini oluştur

        activeFilters = {

            limit: 50,

            decision: decisionInput.value,

            from: from
                ? from.toISOString()
                : "",

            to: to
                ? to.toISOString()
                : ""
        };

        loadEvents();

    } catch (error) {

        filterMessage.className = "status-danger";

        filterMessage.textContent = error.message;
    }
});

// Filtreleri temizleme

clearButton.addEventListener("click", () => {

    if (busy) {
        return;
    }

    filterForm.reset();

    filterMessage.textContent = "";
    filterMessage.className = "";

    activeFilters = {
        limit: 50
    };

    loadEvents();
});

// Tarih seçeneklerini hazırla

initializeDateFilters();

// Sayfa açıldığında olayları yükle

loadEvents();
