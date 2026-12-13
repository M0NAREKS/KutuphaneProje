
// Çalışma modu aynı sekmedeki ekranlar arasında korunur.
const MODE_KEY = "smart_library_mock_mode";
function useMockMode() {
    const requestedMode = new URLSearchParams(window.location.search).get("mode");

    try {
        if (requestedMode === "mock") {
            sessionStorage.setItem(MODE_KEY, "mock");
        } else if (requestedMode === "live") {
            sessionStorage.removeItem(MODE_KEY);
        }

        return sessionStorage.getItem(MODE_KEY) === "mock";
    } catch {
        return requestedMode === "mock";
    }
}

export const USE_MOCK = useMockMode();

// Ortak API adresi

const API_BASE_URL = "/api/v1";
const REQUEST_TIMEOUT_MS = 10000;
const READ_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
let staffSessionRequest;

// HTTP hata kodlarının Türkçe açıklamaları

const HTTP_ERRORS = {

    400: "İşlem kurallarına uygun olmayan istek.",
    401: "Kimlik doğrulama başarısız.",
    403: "Bu işleme erişim yetkiniz bulunmuyor.",
    404: "İstenen kayıt bulunamadı.",
    409: "Kayıt çakışması veya işlem kısıtlaması.",
    422: "Girilen bilgiler geçersiz.",
    429: "Çok fazla giriş denemesi yapıldı. Bir süre sonra tekrar deneyiniz.",
    500: "Sunucuda beklenmeyen bir hata oluştu.",
    502: "Sunucudan geçersiz yanıt alındı.",
    503: "Sunucu şu anda hizmet veremiyor.",
    504: "Sunucu zamanında yanıt vermedi."

};

// API alanlarının Türkçe karşılıkları

const FIELD_NAMES = {

    title: "Kitap adı",
    author: "Yazar",
    isbn: "ISBN",
    book_id: "Kitap kimliği",
    copy_id: "Kopya kimliği",
    barcode: "Barkod",
    rfid_epc: "RFID EPC",
    full_name: "Ad soyad",
    card_uid: "Üye kart kodu",
    is_active: "Üye aktiflik durumu",
    member_id: "Üye kimliği",
    decision: "Karar",
    limit: "Kayıt sınırı",
    from: "Başlangıç tarihi",
    to: "Bitiş tarihi"

};

// API hata nesnesi oluşturma

function createApiError(status, message, detail = null) {

    const error = new Error(message);

    error.name = "ApiError";
    error.status = status;
    error.detail = detail;

    return error;
}

// FastAPI doğrulama hatalarını düzenleme

function formatValidationErrors(details) {

    if (!Array.isArray(details)) {
        return "Girilen bilgiler geçersiz.";
    }

    const messages = details.map(item => {

        const location = Array.isArray(item?.loc)
            ? item.loc
            : [];

        const field = location.length > 0
            ? location[location.length - 1]
            : "";

        const fieldName =
            FIELD_NAMES[field] ??
            (field || "Veri");

        const message = item?.msg ??
            "Geçersiz değer.";

        // Sık karşılaşılan doğrulama hataları

        if (item?.type === "missing") {

            return `${fieldName}: Bu alan zorunludur.`;
        }

        if (item?.type === "string_type") {

            return `${fieldName}: Metin girilmelidir.`;
        }

        if (
            item?.type === "int_type" ||
            item?.type === "int_parsing"
        ) {

            return `${fieldName}: Tam sayı girilmelidir.`;
        }

        if (
            item?.type === "bool_type" ||
            item?.type === "bool_parsing"
        ) {

            return `${fieldName}: Geçerli bir boolean değer gereklidir.`;
        }

        if (item?.type === "string_too_short") {

            return `${fieldName}: Girilen değer çok kısa.`;
        }

        // Diğer doğrulama hataları

        return `${fieldName}: ${message}`;
    });

    return messages.length > 0
        ? messages.join(" | ")
        : "Girilen bilgiler geçersiz.";
}

// Sunucudan gelen hata mesajını hazırlama

function getErrorMessage(status, data) {

    const defaultMessage =
        HTTP_ERRORS[status] ??
        `İstek başarısız. HTTP kodu: ${status}`;

    const detail = data?.detail;

    // FastAPI doğrulama hataları

    if (Array.isArray(detail)) {

        return formatValidationErrors(detail);
    }

    // Sunucudan gelen metin biçimindeki hatalar

    if (
        typeof detail === "string" &&
        detail.trim() !== ""
    ) {

        return `${defaultMessage} ${detail}`;
    }

    return defaultMessage;
}

// Zaman sınırı, yanıt gövdesi okunana kadar geçerlidir.
async function liveRequest(path, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
    let response;
    let data;

    try {
        response = await fetch(
            `${API_BASE_URL}${path}`,
            {
                credentials: "same-origin",
                cache: "no-store",
                redirect: "error",
                ...options,
                signal: controller.signal,
                headers: {
                    "Content-Type": "application/json",
                    ...options.headers
                }
            }
        );
        if (response.status === 204) {
            return null;
        }
        data = await response.json();
    } catch (error) {
        if (controller.signal.aborted) {
            throw createApiError(0, "Sunucu isteği zaman aşımına uğradı. İşlem sonucunu yeniden sorgulayınız.");
        }
        if (!response) {
            throw createApiError(
                0,
                "Sunucuya bağlanılamadı. FastAPI sunucusunun çalıştığını ve bağlantınızı kontrol ediniz."
            );
        }
        throw createApiError(
            response.status,
            response.ok
                ? "Sunucudan geçerli JSON yanıtı alınamadı."
                : getErrorMessage(response.status, null)
        );
    } finally {
        clearTimeout(timeout);
    }

    // HTTP hata kontrolü

    if (!response.ok) {

        throw createApiError(
            response.status,
            getErrorMessage(response.status, data),
            data?.detail
        );
    }

    // Geçerli API yanıtı kontrolü

    if (
        data === null ||
        typeof data !== "object"
    ) {

        throw createApiError(
            response.status,
            "Sunucudan beklenen veri biçimi alınamadı."
        );
    }

    return data;
}

export function getStaffSession({ refresh = false } = {}) {
    if (refresh || !staffSessionRequest) {
        const pending = liveRequest("/auth/session").catch(error => {
            if (staffSessionRequest === pending) {
                staffSessionRequest = undefined;
            }
            throw error;
        });
        staffSessionRequest = pending;
    }
    return staffSessionRequest;
}

export function loginStaff(username, password) {
    return liveRequest("/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password })
    });
}

export function logoutStaff(csrfToken) {
    return liveRequest("/auth/logout", {
        method: "POST",
        headers: { "X-CSRF-Token": csrfToken }
    });
}

export function requireStaffLogin() {
    const next = window.location.pathname + window.location.search;
    window.location.replace(`/login.html?${new URLSearchParams({ next })}`);
}

async function request(path, options = {}) {
    if (USE_MOCK) {
        const { mockRequest } = await import("../mock/mock_api.js");
        return mockRequest(path, options);
    }

    try {
        if (!READ_METHODS.has(options.method ?? "GET")) {
            const session = await getStaffSession();
            if (session.mode === "secure") {
                if (!session.authenticated) {
                    throw createApiError(401, "Oturumunuz sona erdi. Yeniden giriş yapınız.");
                }
                options = {
                    ...options,
                    headers: { ...options.headers, "X-CSRF-Token": session.csrf_token }
                };
            }
        }
        return await liveRequest(path, options);
    } catch (error) {
        if (error.status === 401) {
            requireStaffLogin();
        }
        if (error.status === 403) {
            // Başka bir sekme oturumu değiştirmiş olabilir; işlem kendiliğinden tekrarlanmaz.
            staffSessionRequest = undefined;
        }
        throw error;
    }
}

// ======================================
// ANA PANEL
// ======================================

// Ana panel istatistikleri

export function getDashboard() {

    return request("/dashboard");
}

// ======================================
// CİHAZ YÖNETİMİ
// ======================================

// Cihaz listesi

export function listDevices() {

    return request("/devices");
}

export function listDeviceHealth() {
    return USE_MOCK ? Promise.resolve([]) : request("/devices/health");
}

// ======================================
// RFID KONTROL GEÇMİŞİ
// ======================================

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

        params.set(
            "from",
            filters.from
        );
    }

    if (filters.to) {

        params.set(
            "to",
            filters.to
        );
    }

    return request(
        `/gate/events?${params.toString()}`
    );
}

// ======================================
// KİTAP YÖNETİMİ
// ======================================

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

    return request(
        `/books/${encodeURIComponent(id)}`,
        {

            method: "PATCH",

            body: JSON.stringify(data)
        }
    );
}

// Barkod ile kitap sorgulama

export function getCopyByBarcode(barcode) {

    return request(
        `/copies/by-barcode?${new URLSearchParams({ barcode })}`
    );
}

// ======================================
// ÜYE YÖNETİMİ
// ======================================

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

    return request(
        `/members/${encodeURIComponent(id)}`,
        {

            method: "PATCH",

            body: JSON.stringify(data)
        }
    );
}

// Kart koduyla üye sorgulama

export function getMemberByCard(uid) {

    return request(
        `/members/by-card?${new URLSearchParams({ card_uid: uid })}`
    );
}

// ======================================
// ÖDÜNÇ VE İADE İŞLEMLERİ
// ======================================

// Ödünç kayıtlarını listeleme

export function listLoans() {

    return request("/loans");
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

// ======================================
// RFID EŞLEŞTİRME
// ======================================

// RFID etiketini fiziksel kitapla eşleştirme

export function linkRfid(id, data) {

    return request(
        `/copies/${encodeURIComponent(id)}/rfid`,
        {

            method: "PATCH",

            body: JSON.stringify(data)
        }
    );
}
