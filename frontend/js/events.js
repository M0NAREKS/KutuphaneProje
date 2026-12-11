
import {
    USE_MOCK,
    listEvents
} from "./api.js";

import {
    formatDate,
    decisions,
    decisionClasses,
    reasons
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

// Türkçe tarih ve saat seçeneklerini hazırlama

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

    // Tarih alanları tamamen boşsa filtre uygulama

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

        throw new Error(
            "Geçerli bir yıl giriniz."
        );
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
        0
    );

    // Geçersiz tarih ve saatleri engelle

    if (
        date.getFullYear() !== Number(year) ||
        date.getMonth() !== Number(month) - 1 ||
        date.getDate() !== Number(day) ||
        date.getHours() !== selectedHour ||
        date.getMinutes() !== selectedMinute
    ) {

        throw new Error(
            label + " tarihi veya saati geçersiz."
        );
    }

    return date;
}

// Tarihi UTC biçimine dönüştürme

function toApiDate(date) {

    return date
        ? date.toISOString().replace(/\.\d{3}Z$/, "Z")
        : "";
}

// Olayın etiket sonuçlarını alma

function getResults(event) {

    return Array.isArray(event.results)
        ? event.results
        : [];
}

// Olayın gerekçesini belirleme

function getEventReason(event) {

    // ERROR olaylarının genel gerekçesi

    if (event.reason) {

        return reasons[event.reason] ??
            event.reason;
    }

    // Diğer olaylarda etiket sonuçlarını kullan

    const matchingReasons = getResults(event)

        .filter(
            result => result?.decision === event.decision
        )

        .map(
            result => result.reason
        )

        .filter(Boolean);

    // Tekrarlanan gerekçeleri kaldır

    return [...new Set(matchingReasons)]

        .map(
            reason => reasons[reason] ?? reason
        )

        .join("; ") || "—";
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

// Ayrıntı metni oluşturma

function addDetail(container, label, value) {

    const paragraph = document.createElement("p");

    paragraph.textContent =
        label + ": " + (value ?? "—");

    container.appendChild(paragraph);
}

// Olay ayrıntı panelini oluşturma

function createEventDetails(event) {

    const panel = document.createElement("div");

    panel.className = "event-detail-panel";

    // Genel olay bilgileri

    const meta = document.createElement("div");

    meta.className = "event-meta";

    panel.appendChild(meta);

    addDetail(
        meta,
        "Olay ID",
        event.event_id
    );

    addDetail(
        meta,
        "Cihaz",
        event.device_id
    );

    addDetail(
        meta,
        "Gözlem zamanı",
        formatDate(event.observed_at)
    );

    addDetail(
        meta,
        "Sunucu kayıt zamanı",
        formatDate(event.received_at)
    );

    addDetail(
        meta,
        "Genel gerekçe",
        getEventReason(event)
    );

    const tags = Array.isArray(event.rfid_tags)
        ? event.rfid_tags
        : [];

    addDetail(
        meta,
        "Etiket sayısı",
        tags.length
    );

    // Tam RFID kodlarını gösterme

    tags.forEach((tag, index) => {

        addDetail(
            meta,
            "Okunan EPC " + (index + 1),
            tag
        );
    });

    const results = getResults(event);

    // Etiket sonucu bulunmayan olaylar

    if (results.length === 0) {

        addDetail(
            meta,
            "Etiket sonucu",
            "Ayrıntılı sonuç bulunmuyor."
        );
    }

    // Her RFID etiketi için ayrı kart

    results.forEach((result, index) => {

        const item = document.createElement("div");

        item.className = "tag-result";

        const title = document.createElement("strong");

        title.textContent =
            "Etiket " + (index + 1);

        item.appendChild(title);

        addDetail(
            item,
            "EPC",
            result?.rfid_epc
        );

        addDetail(
            item,
            "Kopya ID",
            result?.copy_id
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

        panel.appendChild(item);
    });

    return panel;
}

// Hücre içinde ana ve ikincil bilgi oluşturma

function addLine(cell, value, className) {

    const line = document.createElement("span");

    line.className = className;

    line.textContent = value ?? "—";

    cell.appendChild(line);

    return line;
}

// RFID olaylarını yeni tabloya yazdırma

function renderEvents(events) {

    // Açık ayrıntıların durumunu koru

    const opened = new Set(

        Array.from(

            eventList.querySelectorAll(
                '.event-toggle[aria-expanded="true"]'
            )

        ).map(button => button.dataset.eventId)
    );

    // Klavye odağını koru

    const focusedId =
        document.activeElement?.classList.contains("event-toggle")

            ? document.activeElement.dataset.eventId

            : null;

    eventList.replaceChildren();

    eventCount.textContent =
        events.length + " olay bulundu.";

    // Boş liste kontrolü

    if (events.length === 0) {

        const row = eventList.insertRow();

        const cell = row.insertCell();

        cell.colSpan = 4;

        cell.textContent =
            "Filtrelere uygun RFID olayı bulunamadı.";

        return;
    }

    events.forEach((event, index) => {

        const row = eventList.insertRow();

        const tags = Array.isArray(event.rfid_tags)
            ? event.rfid_tags
            : [];

        const results = getResults(event);

        const books = results

            .map(result =>

                result?.book_title ??

                (result?.decision === "REVIEW"
                    ? "Tanımsız etiket"
                    : null)
            )

            .filter(Boolean)

            .join(", ");

        // ============================
        // 1. Tarih ve cihaz bilgisi
        // ============================

        const dateCell = row.insertCell();

        addLine(
            dateCell,
            formatDate(event.observed_at),
            "event-main"
        );

        addLine(
            dateCell,
            event.device_id,
            "event-sub"
        );

        // ============================
        // 2. Kitap ve etiket sayısı
        // ============================

        const bookCell = row.insertCell();

        addLine(

            bookCell,

            books ||
            (event.decision === "REVIEW"

                ? "Tanımsız etiket"

                : "Kitap bilgisi alınamadı"),

            "event-main"
        );

        addLine(
            bookCell,
            tags.length + " RFID etiketi",
            "event-sub"
        );

        // ============================
        // 3. Karar ve gerekçe
        // ============================

        const decisionCell = row.insertCell();

        addLine(

            decisionCell,

            decisions[event.decision] ??
            event.decision,

            "event-main " +
            (
                decisionClasses[event.decision] ??
                "status-neutral"
            )
        );

        addLine(
            decisionCell,
            getEventReason(event),
            "event-sub"
        );

        // ============================
        // 4. Ayrıntı butonu
        // ============================

        const detailCell = row.insertCell();

        const button = document.createElement("button");

        button.type = "button";

        button.className =
            "btn-secondary event-toggle";

        button.dataset.eventId =
            String(event.event_id);

        detailCell.appendChild(button);

        // Olayın altında yeni ayrıntı satırı oluştur

        const detailRow = eventList.insertRow();

        detailRow.className =
            "event-detail-row";

        detailRow.id =
            "event-detail-" + index;

        const panelCell = detailRow.insertCell();

        panelCell.colSpan = 4;

        button.setAttribute(
            "aria-controls",
            detailRow.id
        );

        button.setAttribute(
            "aria-label",
            "Olay ayrıntıları: " + event.event_id
        );

        // Ayrıntı panelini açma ve kapatma

        function setOpen(isOpen) {

            if (isOpen && !panelCell.firstChild) {
                panelCell.appendChild(createEventDetails(event));
            }
            detailRow.hidden = !isOpen;

            button.setAttribute(
                "aria-expanded",
                String(isOpen)
            );

            button.textContent = isOpen
                ? "Kapat"
                : "Detay";
        }

        // Önceden açık olan ayrıntıları koru

        setOpen(
            opened.has(button.dataset.eventId)
        );

        button.addEventListener("click", () => {

            setOpen(detailRow.hidden);
        });

        // Otomatik güncellemede klavye odağını koru

        if (focusedId === button.dataset.eventId) {

            button.focus({
                preventScroll: true
            });
        }
    });
}

// Olayları API'den alma

async function loadEvents() {

    if (busy) {

        return;
    }

    clearTimeout(timer);

    busy = true;

    filterButton.disabled = true;

    clearButton.disabled = true;

    try {

        const events = await listEvents(activeFilters);

        if (!Array.isArray(events)) {

            throw new Error(
                "Geçersiz olay listesi."
            );
        }

        // Veri değişmemişse tabloyu yeniden oluşturma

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

            formatDate(new Date());

    } catch (error) {

        pageStatus.className = "status-danger";

        pageStatus.textContent = hasData

            ? "Veri alınamadı — Gösterilen bilgiler eski olabilir. " +
              error.message

            : "RFID olayları alınamadı: " +
              error.message;

        if (hasData) {

            eventList.classList.add("stale-data");

        } else {

            eventList.replaceChildren();

            const row = eventList.insertRow();

            const cell = row.insertCell();

            cell.colSpan = 4;

            cell.textContent =
                "Veri alınamadı.";
        }

        console.error(error);

    } finally {

        busy = false;

        filterButton.disabled = false;

        clearButton.disabled = false;

        // Önceki istek tamamlandıktan sonra 5 saniye bekle

        timer = setTimeout(
            loadEvents,
            5000
        );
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

        activeFilters = {

            limit: 50,

            decision: decisionInput.value,

            from: toApiDate(from),

            to: toApiDate(to)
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

// Tarih seçimlerini hazırla

initializeDateFilters();

// Sayfa açıldığında olayları yükle

loadEvents();
