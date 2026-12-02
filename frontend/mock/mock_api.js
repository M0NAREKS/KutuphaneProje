
// Tarayıcıda örnek verilerin saklanacağı anahtar

const STORAGE_KEY = "smart_library_mock_v1";

// Başlangıç kitap kayıtları

const initialData = {

    members: [
        {
            id: 1,
            full_name: "Test Öğrenci",
            card_uid: "MEM0001",
            is_active: true
        },
        {
            id: 2,
            full_name: "Test Öğrenci 2",
            card_uid: "MEM0002",
            is_active: true
        },
        {
            id: 3,
            full_name: "Pasif Üye",
            card_uid: "MEM0003",
            is_active: false
        }
    ],

    loans: [
        {
            id: 1,
            member_id: 1,
            copy_id: 1,
            borrowed_at: "2026-12-01T15:00:00Z",
            due_at: "2026-12-15T15:00:00Z",
            returned_at: null
        }
    ],

    books: [
        {
            id: 1,
            title: "Suç ve Ceza",
            author: "Fyodor Dostoyevski",
            isbn: null
        },
        {
            id: 2,
            title: "1984",
            author: "George Orwell",
            isbn: null
        },
        {
            id: 3,
            title: "Sefiller",
            author: "Victor Hugo",
            isbn: null
        },
        {
            id: 4,
            title: "Simyacı",
            author: "Paulo Coelho",
            isbn: null
        }
    ],

    copies: [
        {
            id: 1,
            book_id: 1,
            barcode: "BK0001",
            rfid_epc: "E20000000000000000000001",
            is_borrowed: true
        },
        {
            id: 2,
            book_id: 2,
            barcode: "BK0002",
            rfid_epc: "E20000000000000000000002",
            is_borrowed: false
        },
        {
            id: 3,
            book_id: 3,
            barcode: "BK0003",
            rfid_epc: "E20000000000000000000003",
            is_borrowed: false
        },
        {
            id: 4,
            book_id: 4,
            barcode: "BK0004",
            rfid_epc: "E20000000000000000000004",
            is_borrowed: false
        }
    ]
};

// Örnek cihaz bilgileri

const devices = [
    {
        id: "GATE_01",
        name: "Kütüphane Kapısı",
        reader_mode: "mock",
        last_seen_at: new Date().toISOString(),
        is_online: true
    }
];

// Örnek RFID olayları


// Örnek RFID kontrol olayları

const events = [

    {
        event_id: "EVENT_05",
        device_id: "GATE_01",
        rfid_tags: [
            "E20000000000000000000001",
            "E20000000000000000000002"
        ],
        decision: "DENY",
        reason: "NOT_BORROWED",
        results: [
            {
                rfid_epc: "E20000000000000000000001",
                book_title: "Suç ve Ceza",
                decision: "ALLOW",
                reason: "ACTIVE_LOAN"
            },
            {
                rfid_epc: "E20000000000000000000002",
                book_title: "1984",
                decision: "DENY",
                reason: "NOT_BORROWED"
            }
        ],
        observed_at: "2026-12-01T15:40:00Z",
        received_at: "2026-12-01T15:40:01Z"
    },

    {
        event_id: "EVENT_04",
        device_id: "GATE_01",
        rfid_tags: ["E20000000000000000000003"],
        decision: "ERROR",
        reason: "API_UNAVAILABLE",
        results: [],
        observed_at: "2026-12-01T15:38:00Z",
        received_at: "2026-12-01T15:38:01Z"
    },

    {
        event_id: "EVENT_03",
        device_id: "GATE_01",
        rfid_tags: ["E20000000000000000009999"],
        decision: "REVIEW",
        reason: "UNKNOWN_TAG",
        results: [
            {
                rfid_epc: "E20000000000000000009999",
                book_title: null,
                decision: "REVIEW",
                reason: "UNKNOWN_TAG"
            }
        ],
        observed_at: "2026-12-01T15:36:00Z",
        received_at: "2026-12-01T15:36:01Z"
    },

    {
        event_id: "EVENT_02",
        device_id: "GATE_01",
        rfid_tags: ["E20000000000000000000002"],
        decision: "DENY",
        reason: "NOT_BORROWED",
        results: [
            {
                rfid_epc: "E20000000000000000000002",
                book_title: "1984",
                decision: "DENY",
                reason: "NOT_BORROWED"
            }
        ],
        observed_at: "2026-12-01T15:32:00Z",
        received_at: "2026-12-01T15:32:01Z"
    },

    {
        event_id: "EVENT_01",
        device_id: "GATE_01",
        rfid_tags: ["E20000000000000000000001"],
        decision: "ALLOW",
        reason: "ACTIVE_LOAN",
        results: [
            {
                rfid_epc: "E20000000000000000000001",
                book_title: "Suç ve Ceza",
                decision: "ALLOW",
                reason: "ACTIVE_LOAN"
            }
        ],
        observed_at: "2026-12-01T15:30:00Z",
        received_at: "2026-12-01T15:30:01Z"
    }

];

// Kaydedilmiş verileri okuma

function loadData() {

    const saved = localStorage.getItem(STORAGE_KEY);

    if (saved) {

        const data = JSON.parse(saved);

        return {
            ...structuredClone(initialData),
            ...data
        };
    }

    return structuredClone(initialData);
}

// Verileri tarayıcıya kaydetme

function saveData(data) {

    localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(data)
    );
}

// Yeni benzersiz ID oluşturma

function nextId(items) {

    return Math.max(
        0,
        ...items.map(item => item.id)
    ) + 1;
}

// Kitap ve kopya bilgilerini birleştirme

function expandCopy(copy, books) {

    const book = books.find(
        item => item.id === copy.book_id
    );

    return {
        ...copy,
        title: book.title,
        author: book.author,
        isbn: book.isbn
    };
}

// Örnek API hata cevabı

function apiError(status, message) {

    const error = new Error(message);
    error.status = status;

    throw error;
}

// Mock API istekleri

export async function mockRequest(path, options = {}) {

    const data = loadData();

    const method = options.method || "GET";

    const body = options.body
        ? JSON.parse(options.body)
        : {};

    // Ana panel

    if (path === "/dashboard" && method === "GET") {

        return {
            total_copies: data.copies.length,

            active_loans: data.copies.filter(
                copy => copy.is_borrowed
            ).length,

            active_members: data.members.filter(
                member => member.is_active
            ).length,

            denied_events: events.filter(
                event => event.decision === "DENY"
            ).length,

            online_devices: devices.filter(
                device => device.is_online
            ).length,

            total_devices: devices.length
        };
    }

    // Cihaz listesi

    if (path === "/devices" && method === "GET") {
        return devices;
    }

    // RFID olayları

    
// RFID olaylarını filtreleme

if (
    (path === "/gate/events" ||
     path.startsWith("/gate/events?")) &&
    method === "GET"
) {

    const url = new URL(
        path,
        "http://localhost"
    );

    const params = url.searchParams;

    const decision = params.get("decision");
    const from = params.get("from");
    const to = params.get("to");

    const limit = Number(
        params.get("limit") ?? 50
    );

    if (
        !Number.isInteger(limit) ||
        limit < 1 ||
        limit > 100
    ) {
        apiError(422, "Geçersiz kayıt sınırı.");
    }

    const fromTime = from ? Date.parse(from) : null;
    const toTime = to ? Date.parse(to) : null;

    if (
        (from && !Number.isFinite(fromTime)) ||
        (to && !Number.isFinite(toTime))
    ) {
        apiError(422, "Geçersiz tarih.");
    }

    if (
        fromTime !== null &&
        toTime !== null &&
        fromTime > toTime
    ) {
        apiError(422, "Geçersiz tarih aralığı.");
    }

    let filtered = [...events];

    // Karar filtresi

    if (decision) {

        filtered = filtered.filter(
            event => event.decision === decision
        );
    }

    // Başlangıç tarihi

    if (fromTime !== null) {

        filtered = filtered.filter(
            event =>
                Date.parse(event.observed_at) >= fromTime
        );
    }

    // Bitiş tarihi

    if (toTime !== null) {

        filtered = filtered.filter(
            event =>
                Date.parse(event.observed_at) <= toTime
        );
    }

    // En yeni olay önce

    filtered.sort(
        (a, b) =>
            Date.parse(b.observed_at) -
            Date.parse(a.observed_at)
    );

    // İstenen sayıda kayıt döndür

    return filtered.slice(0, limit);
}


    // Kitap listesi

    if (path === "/books" && method === "GET") {
        return data.books;
    }

    // Fiziksel kopya listesi

    if (path === "/copies" && method === "GET") {

        return data.copies.map(
            copy => expandCopy(copy, data.books)
        );
    }

    // Yeni kitap oluşturma

    if (path === "/books" && method === "POST") {

        const title = (body.title || "").trim();
        const author = (body.author || "").trim();

        if (!title || !author) {
            apiError(422, "Kitap adı ve yazar zorunludur.");
        }

        const book = {
            id: nextId(data.books),
            title: title,
            author: author,
            isbn: body.isbn?.trim() || null
        };

        data.books.push(book);

        saveData(data);

        return book;
    }

    // Fiziksel kopya oluşturma

    if (path === "/copies" && method === "POST") {

        const book = data.books.find(
            item => item.id === body.book_id
        );

        if (!book) {
            apiError(404, "Kitap bulunamadı.");
        }

        const barcode = (body.barcode || "").trim();

        if (!barcode) {
            apiError(422, "Barkod boş bırakılamaz.");
        }

        const duplicate = data.copies.some(
            copy => copy.barcode === barcode
        );

        if (duplicate) {
            apiError(409, "Bu barkod zaten kayıtlı.");
        }

        const copy = {
            id: nextId(data.copies),
            book_id: book.id,
            barcode: barcode,
            rfid_epc: null,
            is_borrowed: false
        };

        data.copies.push(copy);

        saveData(data);

        return expandCopy(copy, data.books);
    }

    // Kitap bilgilerini güncelleme

    if (path.startsWith("/books/") &&
        method === "PATCH") {

        const id = Number(path.split("/")[2]);

        const book = data.books.find(
            item => item.id === id
        );

        if (!book) {
            apiError(404, "Kitap bulunamadı.");
        }

        const title = (body.title ?? book.title).trim();
        const author = (body.author ?? book.author).trim();

        if (!title || !author) {
            apiError(422, "Kitap adı ve yazar zorunludur.");
        }

        book.title = title;
        book.author = author;

        if ("isbn" in body) {
            book.isbn = body.isbn?.trim() || null;
        }

        saveData(data);

        return book;
    }

    // Üye listesi

    if (path === "/members" && method === "GET") {
        return data.members;
    }

    // Kart koduyla üye sorgulama

    if (path.startsWith("/members/by-card/") &&
        method === "GET") {

        const uid = decodeURIComponent(
            path.split("/")[3]
        );

        const member = data.members.find(
            item => item.card_uid === uid
        );

        if (!member) {
            apiError(404, "Üye bulunamadı.");
        }

        return member;
    }

    // Yeni üye oluşturma

    if (path === "/members" && method === "POST") {

        const fullName = (body.full_name || "").trim();
        const cardUid = (body.card_uid || "").trim();

        if (!fullName || !cardUid) {
            apiError(422, "Ad soyad ve kart kodu zorunludur.");
        }

        if (data.members.some(
            member => member.card_uid === cardUid
        )) {
            apiError(409, "Bu kart kodu zaten kayıtlı.");
        }

        if (typeof body.is_active !== "boolean") {
            apiError(422, "Geçersiz üyelik durumu.");
        }

        const member = {
            id: nextId(data.members),
            full_name: fullName,
            card_uid: cardUid,
            is_active: body.is_active
        };

        data.members.push(member);

        saveData(data);

        return member;
    }

    // Üye bilgilerini güncelleme

    if (path.startsWith("/members/") &&
        method === "PATCH") {

        const id = Number(path.split("/")[2]);

        const member = data.members.find(
            item => item.id === id
        );

        if (!member) {
            apiError(404, "Üye bulunamadı.");
        }

        const fullName =
            (body.full_name ?? member.full_name).trim();

        const cardUid =
            (body.card_uid ?? member.card_uid).trim();

        if (!fullName || !cardUid) {
            apiError(422, "Ad soyad ve kart kodu zorunludur.");
        }

        const duplicate = data.members.some(
            item => item.card_uid === cardUid &&
                    item.id !== id
        );

        if (duplicate) {
            apiError(409, "Bu kart kodu başka bir üyeye ait.");
        }

        const isActive =
            body.is_active ?? member.is_active;

        if (typeof isActive !== "boolean") {
            apiError(422, "Geçersiz üyelik durumu.");
        }

        member.full_name = fullName;
        member.card_uid = cardUid;
        member.is_active = isActive;

        saveData(data);

        return member;
    }

    // Ödünç kayıtlarını listeleme

    if (path === "/loans" && method === "GET") {

        return data.loans.map(loan => {

            const member = data.members.find(
                item => item.id === loan.member_id
            );

            const copy = data.copies.find(
                item => item.id === loan.copy_id
            );

            const book = data.books.find(
                item => item.id === copy?.book_id
            );

            return {
                ...loan,
                member_name: member?.full_name,
                book_title: book?.title,
                barcode: copy?.barcode
            };
        });
    }

    // Barkod ile fiziksel kitap sorgulama

    if (path.startsWith("/copies/by-barcode/") &&
        method === "GET") {

        const barcode = decodeURIComponent(
            path.split("/")[3]
        );

        const copy = data.copies.find(
            item => item.barcode === barcode
        );

        if (!copy) {
            apiError(404, "Kitap bulunamadı.");
        }

        return expandCopy(copy, data.books);
    }

    // Kitap ödünç verme

    if (path === "/loans/borrow" &&
        method === "POST") {

        const member = data.members.find(
            item => item.id === body.member_id
        );

        const copy = data.copies.find(
            item => item.id === body.copy_id
        );

        // Üye kontrolü

        if (!member) {
            apiError(404, "Üye bulunamadı.");
        }

        if (!member.is_active) {
            apiError(400, "Pasif üyeye kitap ödünç verilemez.");
        }

        // Kitap kontrolü

        if (!copy) {
            apiError(404, "Kitap bulunamadı.");
        }

        const activeLoan = data.loans.some(
            loan => loan.copy_id === copy.id &&
                    loan.returned_at === null
        );

        if (activeLoan || copy.is_borrowed) {
            apiError(400, "Bu kitap zaten ödünçte.");
        }

        // Ödünç ve son iade tarihlerini hesaplama

        const borrowedAt = new Date();

        const dueAt = new Date(
            borrowedAt.getTime() +
            14 * 24 * 60 * 60 * 1000
        );

        // Yeni ödünç kaydı

        const loan = {
            id: nextId(data.loans),
            member_id: member.id,
            copy_id: copy.id,
            borrowed_at: borrowedAt.toISOString(),
            due_at: dueAt.toISOString(),
            returned_at: null
        };

        // Kitap durumunu güncelleme

        copy.is_borrowed = true;

        data.loans.push(loan);

        saveData(data);

        return loan;
    }

    // Kitap iade işlemi

    if (path === "/loans/return" &&
        method === "POST") {

        const copy = data.copies.find(
            item => item.id === body.copy_id
        );

        // Kitap mevcut mu?

        if (!copy) {
            apiError(404, "Kitap bulunamadı.");
        }

        // Aktif ödünç kaydını bul

        const loan = data.loans.find(
            item => item.copy_id === copy.id &&
                    item.returned_at === null
        );

        // Aktif ödünç kaydı yoksa işlemi reddet

        if (!loan) {
            apiError(
                400,
                "Bu kitabın aktif ödünç kaydı bulunmuyor."
            );
        }

        // İade tarihini kaydet

        loan.returned_at = new Date().toISOString();

        // Kitabı yeniden kullanılabilir hale getir

        copy.is_borrowed = false;

        // Güncellenen verileri kaydet

        saveData(data);

        return loan;
    }

    // RFID etiketi eşleştirme

    if (
        /^\/copies\/\d+\/rfid$/.test(path) &&
        method === "PATCH"
    ) {

        const id = Number(path.split("/")[2]);

        const copy = data.copies.find(
            item => item.id === id
        );

        if (!copy) {
            apiError(404, "Kitap bulunamadı.");
        }

        // EPC kodunu standart biçime dönüştür

        const epc = (body.rfid_epc || "")
            .trim()
            .toUpperCase();

        if (!epc) {
            apiError(422, "RFID kodu boş bırakılamaz.");
        }

        // Başka bir kitapta aynı EPC var mı?

        const duplicate = data.copies.some(
            item => item.rfid_epc === epc &&
                    item.id !== id
        );

        if (duplicate) {

            apiError(
                409,
                "Bu RFID etiketi başka bir kitaba ait."
            );
        }

        // RFID kodunu fiziksel kopyaya kaydet

        copy.rfid_epc = epc;

        saveData(data);

        return expandCopy(copy, data.books);
    }

    apiError(404, "Mock API: İstek bulunamadı.");
}
