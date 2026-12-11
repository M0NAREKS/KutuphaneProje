
// SmartLibrary ortak yardımcı fonksiyonları

// Tarihi Türkçe ve 24 saatlik biçime dönüştürme

export function formatDate(value, emptyText = "—") {

    if (!value) {
        return emptyText;
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return "Geçersiz tarih";
    }

    return date.toLocaleString("tr-TR", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false
    });
}

// RFID kararlarının Türkçe karşılıkları

export const decisions = Object.freeze({
    ALLOW: "Onaylandı",
    DENY: "Reddedildi",
    REVIEW: "Manuel kontrol",
    ERROR: "Bağlantı / sistem hatası"
});

// RFID karar renkleri

export const decisionClasses = Object.freeze({
    ALLOW: "status-success",
    DENY: "status-danger",
    REVIEW: "status-warning",
    ERROR: "status-neutral"
});

// RFID karar gerekçeleri

export const reasons = Object.freeze({
    ACTIVE_LOAN: "Aktif ödünç kaydı var",
    NOT_BORROWED: "Kitap ödünç alınmamış",
    UNKNOWN_TAG: "Tanımsız RFID etiketi",
    API_UNAVAILABLE: "API bağlantısı kurulamadı",
    INVALID_RESPONSE: "Geçersiz API cevabı"
});

// HTML elemanına güvenli metin yazdırma

export function setText(id, value) {

    const element = document.getElementById(id);

    if (element) {
        element.textContent = value ?? "—";
    }
}

// Tablo hücresi oluşturma

export function addCell(row, value) {

    const cell = row.insertCell();

    cell.textContent = value ?? "—";

    return cell;
}
