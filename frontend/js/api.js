
import { mockRequest } from "../mock/mock_api.js";

// Geliştirme modu

export const USE_MOCK = true;

const API_BASE_URL = "/api/v1";

// Ortak API istek fonksiyonu

async function request(path, options = {}) {

    if (USE_MOCK) {
        return await mockRequest(path, options);
    }

    const response = await fetch(
        `${API_BASE_URL}${path}`,
        {
            ...options,
            headers: {
                "Content-Type": "application/json",
                ...options.headers
            }
        }
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        const detail = data?.detail;

        throw new Error(
            typeof detail === "string"
                ? detail
                : `İstek başarısız: ${response.status}`
        );
    }

    if (data === null) {
        throw new Error("Sunucudan geçerli JSON alınamadı.");
    }

    return data;
}

// Ana panel istatistikleri

export function getDashboard() {
    return request("/dashboard");
}

// Cihaz listesi

export function listDevices() {
    return request("/devices");
}

// Son RFID olayları


// RFID olaylarını listeleme

export function listEvents(filters = {}) {

    const params = new URLSearchParams();

    params.set(
        "limit",
        filters.limit ?? 5
    );

    if (filters.decision) {

        params.set(
            "decision",
            filters.decision
        );
    }

    if (filters.from) {
        params.set("from", filters.from);
    }

    if (filters.to) {
        params.set("to", filters.to);
    }

    return request(
        `/gate/events?${params.toString()}`
    );
}

// Fiziksel kitap kopyalarını listeleme

export function listCopies() {
    return request("/copies");
}

// Kitap kayıtlarını listeleme

export function listBooks() {
    return request("/books");
}

// Yeni kitap ekleme

export function createBook(data) {

    return request("/books", {
        method: "POST",
        body: JSON.stringify(data)
    });
}

// Fiziksel kopya ekleme

export function createCopy(data) {

    return request("/copies", {
        method: "POST",
        body: JSON.stringify(data)
    });
}

// Kitap bilgilerini güncelleme

export function updateBook(id, data) {

    return request(`/books/${id}`, {
        method: "PATCH",
        body: JSON.stringify(data)
    });
}

// Üye listesi

export function listMembers() {
    return request("/members");
}

// Yeni üye oluşturma

export function createMember(data) {

    return request("/members", {
        method: "POST",
        body: JSON.stringify(data)
    });
}

// Üye bilgilerini güncelleme

export function updateMember(id, data) {

    return request(`/members/${id}`, {
        method: "PATCH",
        body: JSON.stringify(data)
    });
}

// Kart koduyla üye sorgulama

export function getMemberByCard(uid) {

    return request(
        `/members/by-card/${encodeURIComponent(uid)}`
    );
}

// Ödünç kayıtlarını listeleme

export function listLoans() {
    return request("/loans");
}

// Barkod ile kitap sorgulama

export function getCopyByBarcode(barcode) {

    return request(
        `/copies/by-barcode/${encodeURIComponent(barcode)}`
    );
}

// Kitap ödünç verme

export function borrowBook(data) {

    return request("/loans/borrow", {
        method: "POST",
        body: JSON.stringify(data)
    });
}

// Kitap iade etme

export function returnBook(data) {

    return request("/loans/return", {
        method: "POST",
        body: JSON.stringify(data)
    });
}

// RFID etiketini fiziksel kitapla eşleştirme

export function linkRfid(id, data) {

    return request(`/copies/${id}/rfid`, {

        method: "PATCH",

        body: JSON.stringify(data)

    });
}
