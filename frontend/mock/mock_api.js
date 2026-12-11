
// SmartLibrary — geliştirme amaçlı örnek API

const STORAGE_KEY = "smart_library_mock_v1";

// Başlangıç verileri

const initialData = {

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
            rfid_epc: "E20000000000000000000001"
        },
        {
            id: 2,
            book_id: 2,
            barcode: "BK0002",
            rfid_epc: "E20000000000000000000002"
        },
        {
            id: 3,
            book_id: 3,
            barcode: "BK0003",
            rfid_epc: "E20000000000000000000003"
        },
        {
            id: 4,
            book_id: 4,
            barcode: "BK0004",
            rfid_epc: "E20000000000000000000004"
        }
    ],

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
    ]
};

// Tarihler UTC ve saniye hassasiyetinde

function utcDate(date = new Date()) {
    return date.toISOString()
        .replace(/\.\d{3}Z$/, "Z");
}

// Temsili cihaz — gerçek heartbeat bağlantısı değildir

const devices = [
    {
        id: "GATE_01",
        name: "Kütüphane Kapısı",
        reader_mode: "MOCK",
        last_seen_at: utcDate(),
        is_online: true
    }
];

// Örnek RFID etiket sonuçları

const allowedTag = {
    rfid_epc: "E20000000000000000000001",
    copy_id: 1,
    book_title: "Suç ve Ceza",
    decision: "ALLOW",
    reason: "ACTIVE_LOAN"
};

const deniedTag = {
    rfid_epc: "E20000000000000000000002",
    copy_id: 2,
    book_title: "1984",
    decision: "DENY",
    reason: "NOT_BORROWED"
};

const unknownTag = {
    rfid_epc: "E20000000000000000009999",
    copy_id: null,
    book_title: null,
    decision: "REVIEW",
    reason: "UNKNOWN_TAG"
};

// Örnek geçmiş olay oluşturma

function sampleEvent(
    id,
    minute,
    decision,
    results,
    reason = null,
    tags = null
) {

    return {
        event_id:
            `550e8400-e29b-41d4-a716-${String(id).padStart(12, "0")}`,

        device_id: "GATE_01",

        rfid_tags:
            tags ?? results.map(result => result.rfid_epc),

        decision,
        reason,
        results,

        observed_at:
            `2026-12-01T15:${minute}:00Z`,

        received_at:
            `2026-12-01T15:${minute}:01Z`
    };
}

// Geçmiş olaylar güncel ödünç durumundan bağımsızdır

const events = [

    sampleEvent(
        5, 40, "DENY",
        [allowedTag, deniedTag]
    ),

    sampleEvent(
        4, 38, "ERROR",
        [],
        "API_UNAVAILABLE",
        ["E20000000000000000000003"]
    ),

    sampleEvent(
        3, 36, "REVIEW",
        [unknownTag]
    ),

    sampleEvent(
        2, 32, "DENY",
        [deniedTag]
    ),

    sampleEvent(
        1, 30, "ALLOW",
        [allowedTag]
    )
];

// Mevcut tarayıcı kayıtlarını koru

function loadData() {

    const saved = localStorage.getItem(STORAGE_KEY);

    const data = {
        ...structuredClone(initialData),
        ...(saved ? JSON.parse(saved) : {})
    };

    // Eski kayıtlardaki saklanmış ödünç durumunu kaldır

    data.copies = data.copies.map(
        ({ is_borrowed, ...copy }) => copy
    );

    return data;
}

// Verileri kaydetme

function saveData(data) {

    localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(data)
    );
}

// Yeni benzersiz kimlik oluşturma

function nextId(items) {

    return Math.max(
        0,
        ...items.map(item => item.id)
    ) + 1;
}

// API hata nesnesi oluşturma

function apiError(status, message) {

    const error = new Error(message);

    error.name = "ApiError";
    error.status = status;
    error.detail = message;

    throw error;
}

// Zorunlu metin alanlarını doğrulama

function requiredText(value, label) {

    if (
        typeof value !== "string" ||
        !value.trim()
    ) {

        apiError(
            422,
            `${label} boş bırakılamaz ve metin olmalıdır.`
        );
    }

    return value.trim();
}

// ISBN doğrulama

function optionalIsbn(value) {

    if (value == null) {
        return null;
    }

    if (typeof value !== "string") {
        apiError(422, "ISBN metin olmalıdır.");
    }

    return value.trim() || null;
}

// Boolean doğrulama

function requiredBoolean(value) {

    if (typeof value !== "boolean") {

        apiError(
            422,
            "Geçersiz üyelik durumu."
        );
    }

    return value;
}

// Kimlik doğrulama

function requiredId(value) {

    if (!Number.isInteger(value)) {

        apiError(
            422,
            "Kimlik tam sayı olmalıdır."
        );
    }

    return value;
}

// Kimlik üzerinden kayıt bulma

function findRecord(items, id, message) {

    requiredId(id);

    const record = items.find(
        item => item.id === id
    );

    if (!record) {
        apiError(404, message);
    }

    return record;
}

// Aktif ödünç kaydını bulma

function activeLoan(data, copyId) {

    return data.loans.find(
        loan =>
            loan.copy_id === copyId &&
            loan.returned_at === null
    );
}

// Kitap ve kopya bilgilerini birleştirme

function expandCopy(copy, data) {

    const book = data.books.find(
        item => item.id === copy.book_id
    );

    return {
        ...copy,

        title: book.title,
        author: book.author,
        isbn: book.isbn,

        is_borrowed: Boolean(
            activeLoan(data, copy.id)
        )
    };
}

// Tarih parametresini doğrulama

function readTimestamp(value) {

    if (value === null) {
        return null;
    }

    const time = Date.parse(value);

    const pattern =
        /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})$/i;

    if (
        !pattern.test(value) ||
        !Number.isFinite(time)
    ) {

        apiError(
            422,
            "Tarih, saat dilimi içeren ISO 8601 biçiminde olmalıdır."
        );
    }

    return time;
}

// RFID olaylarını filtreleme

function listMockEvents(params) {

    const limit = Number(
        params.get("limit") ?? 50
    );

    const decision = params.get("decision");

    if (
        !Number.isInteger(limit) ||
        limit < 1 ||
        limit > 100
    ) {

        apiError(
            422,
            "Kayıt sınırı 1–100 arasında olmalıdır."
        );
    }

    const validDecisions = [
        "ALLOW",
        "DENY",
        "REVIEW",
        "ERROR"
    ];

    if (
        decision !== null &&
        !validDecisions.includes(decision)
    ) {

        apiError(
            422,
            "Geçersiz karar filtresi."
        );
    }

    const from = readTimestamp(
        params.get("from")
    );

    const to = readTimestamp(
        params.get("to")
    );

    if (
        from !== null &&
        to !== null &&
        from > to
    ) {

        apiError(
            422,
            "Geçersiz tarih aralığı."
        );
    }

    const filtered = events.filter(event => {

        const time = Date.parse(
            event.observed_at
        );

        return (
            (decision === null ||
             event.decision === decision) &&

            (from === null ||
             time >= from) &&

            (to === null ||
             time <= to)
        );
    });

    // En yeni olay önce

    filtered.sort(
        (a, b) =>
            Date.parse(b.observed_at) -
            Date.parse(a.observed_at) ||

            Date.parse(b.received_at) -
            Date.parse(a.received_at)
    );

    return structuredClone(
        filtered.slice(0, limit)
    );
}

// ======================================
// ORTAK MOCK API İSTEK NOKTASI
// ======================================

export async function mockRequest(
    path,
    options = {}
) {

    const data = loadData();

    const method = options.method || "GET";

    const url = new URL(
        path,
        "http://localhost"
    );

    const route = url.pathname;

    let body;

    try {

        body = options.body === undefined
            ? {}
            : JSON.parse(options.body);

    } catch {

        apiError(422, "Geçersiz JSON.");
    }

    if (
        !body ||
        typeof body !== "object" ||
        Array.isArray(body)
    ) {

        apiError(
            422,
            "Geçersiz istek gövdesi."
        );
    }

    // ======================================
    // SUNUCU DURUMU
    // ======================================

    if (
        method === "GET" &&
        route === "/health"
    ) {

        return {
            status: "ok"
        };
    }

    // ======================================
    // ANA PANEL
    // ======================================

    if (
        method === "GET" &&
        route === "/dashboard"
    ) {

        return {

            total_copies: data.copies.length,

            active_loans: data.loans.filter(
                loan => loan.returned_at === null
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

    // ======================================
    // CİHAZ YÖNETİMİ
    // ======================================

    if (
        method === "GET" &&
        route === "/devices"
    ) {

        return structuredClone(devices);
    }

    // ======================================
    // RFID OLAY GEÇMİŞİ
    // ======================================

    if (
        method === "GET" &&
        route === "/gate/events"
    ) {

        return listMockEvents(
            url.searchParams
        );
    }

    // ======================================
    // KİTAP YÖNETİMİ
    // ======================================

    // Kitap listesi

    if (
        method === "GET" &&
        route === "/books"
    ) {

        return data.books;
    }

    // Fiziksel kopya listesi

    if (
        method === "GET" &&
        route === "/copies"
    ) {

        return data.copies.map(
            copy => expandCopy(copy, data)
        );
    }

    // Yeni kitap oluşturma

    if (
        method === "POST" &&
        route === "/books"
    ) {

        const book = {

            id: nextId(data.books),

            title: requiredText(
                body.title,
                "Kitap adı"
            ),

            author: requiredText(
                body.author,
                "Yazar"
            ),

            isbn: optionalIsbn(body.isbn)
        };

        data.books.push(book);

        saveData(data);

        return book;
    }

    // Kitap bilgilerini güncelleme

    if (
        method === "PATCH" &&
        /^\/books\/\d+$/.test(route)
    ) {

        const book = findRecord(
            data.books,
            Number(route.split("/")[2]),
            "Kitap bulunamadı."
        );

        if ("title" in body) {

            book.title = requiredText(
                body.title,
                "Kitap adı"
            );
        }

        if ("author" in body) {

            book.author = requiredText(
                body.author,
                "Yazar"
            );
        }

        if ("isbn" in body) {

            book.isbn = optionalIsbn(
                body.isbn
            );
        }

        saveData(data);

        return book;
    }

    // Fiziksel kopya oluşturma

    if (
        method === "POST" &&
        route === "/copies"
    ) {

        const barcode = requiredText(
            body.barcode,
            "Barkod"
        );

        const book = findRecord(
            data.books,
            body.book_id,
            "Kitap bulunamadı."
        );

        if (
            data.copies.some(
                copy => copy.barcode === barcode
            )
        ) {

            apiError(
                409,
                "Bu barkod zaten kayıtlı."
            );
        }

        const copy = {
            id: nextId(data.copies),
            book_id: book.id,
            barcode,
            rfid_epc: null
        };

        data.copies.push(copy);

        saveData(data);

        return expandCopy(copy, data);
    }

    // Barkod ile kopya sorgulama

    if (
        method === "GET" &&
        route.startsWith("/copies/by-barcode/")
    ) {

        const barcode = decodeURIComponent(
            route.slice(
                "/copies/by-barcode/".length
            )
        ).trim();

        const copy = data.copies.find(
            item => item.barcode === barcode
        );

        if (!copy) {

            apiError(
                404,
                "Kitap bulunamadı."
            );
        }

        return expandCopy(copy, data);
    }

    // ======================================
    // ÜYE YÖNETİMİ
    // ======================================

    // Üye listesi

    if (
        method === "GET" &&
        route === "/members"
    ) {

        return data.members;
    }

    // Kart koduyla üye sorgulama

    if (
        method === "GET" &&
        route.startsWith("/members/by-card/")
    ) {

        const uid = decodeURIComponent(
            route.slice(
                "/members/by-card/".length
            )
        ).trim();

        const member = data.members.find(
            item => item.card_uid === uid
        );

        if (!member) {

            apiError(
                404,
                "Üye bulunamadı."
            );
        }

        return member;
    }

    // Yeni üye oluşturma

    if (
        method === "POST" &&
        route === "/members"
    ) {

        const fullName = requiredText(
            body.full_name,
            "Ad soyad"
        );

        const cardUid = requiredText(
            body.card_uid,
            "Kart kodu"
        );

        const isActive = requiredBoolean(
            body.is_active
        );

        if (
            data.members.some(
                member => member.card_uid === cardUid
            )
        ) {

            apiError(
                409,
                "Bu kart kodu zaten kayıtlı."
            );
        }

        const member = {
            id: nextId(data.members),
            full_name: fullName,
            card_uid: cardUid,
            is_active: isActive
        };

        data.members.push(member);

        saveData(data);

        return member;
    }

    // Üye bilgilerini güncelleme

    if (
        method === "PATCH" &&
        /^\/members\/\d+$/.test(route)
    ) {

        const member = findRecord(
            data.members,
            Number(route.split("/")[2]),
            "Üye bulunamadı."
        );

        if ("full_name" in body) {

            member.full_name = requiredText(
                body.full_name,
                "Ad soyad"
            );
        }

        if ("card_uid" in body) {

            const uid = requiredText(
                body.card_uid,
                "Kart kodu"
            );

            const duplicate = data.members.some(
                item =>
                    item.id !== member.id &&
                    item.card_uid === uid
            );

            if (duplicate) {

                apiError(
                    409,
                    "Bu kart kodu başka bir üyeye ait."
                );
            }

            member.card_uid = uid;
        }

        if ("is_active" in body) {

            member.is_active = requiredBoolean(
                body.is_active
            );
        }

        saveData(data);

        return member;
    }

    // ======================================
    // ÖDÜNÇ VE İADE İŞLEMLERİ
    // ======================================

    // Ödünç kayıtlarını listeleme

    if (
        method === "GET" &&
        route === "/loans"
    ) {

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

        }).sort(

            (a, b) =>
                Date.parse(b.borrowed_at) -
                Date.parse(a.borrowed_at) ||

                b.id - a.id
        );
    }

    // Kitap ödünç verme

    if (
        method === "POST" &&
        route === "/loans/borrow"
    ) {

        requiredId(body.member_id);
        requiredId(body.copy_id);

        // Önce kayıtların varlığını kontrol et

        const member = findRecord(
            data.members,
            body.member_id,
            "Üye bulunamadı."
        );

        const copy = findRecord(
            data.copies,
            body.copy_id,
            "Kitap bulunamadı."
        );

        // Pasif üye kontrolü

        if (!member.is_active) {

            apiError(
                400,
                "Pasif üyeye kitap ödünç verilemez."
            );
        }

        // Aktif ödünç kontrolü

        if (activeLoan(data, copy.id)) {

            apiError(
                409,
                "Bu kitap zaten ödünçte."
            );
        }

        const now = new Date();

        const loan = {

            id: nextId(data.loans),

            member_id: member.id,

            copy_id: copy.id,

            borrowed_at: utcDate(now),

            due_at: utcDate(
                new Date(
                    now.getTime() +
                    14 * 86400000
                )
            ),

            returned_at: null
        };

        data.loans.push(loan);

        saveData(data);

        return loan;
    }

    // Kitap iade etme

    if (
        method === "POST" &&
        route === "/loans/return"
    ) {

        const copy = findRecord(
            data.copies,
            body.copy_id,
            "Kitap bulunamadı."
        );

        const loan = activeLoan(
            data,
            copy.id
        );

        if (!loan) {

            apiError(
                409,
                "Bu kitabın aktif ödünç kaydı bulunmuyor."
            );
        }

        loan.returned_at = utcDate();

        saveData(data);

        return loan;
    }

    // ======================================
    // RFID EŞLEŞTİRME
    // ======================================

    if (
        method === "PATCH" &&
        /^\/copies\/\d+\/rfid$/.test(route)
    ) {

        // EPC normalleştirme

        const epc = requiredText(
            body.rfid_epc,
            "RFID EPC"
        ).toUpperCase();

        // Onaltılık karakter kontrolü

        if (!/^[0-9A-F]+$/.test(epc)) {

            apiError(
                422,
                "RFID EPC yalnızca 0-9 ve A-F karakterlerinden oluşmalıdır."
            );
        }

        const copy = findRecord(
            data.copies,
            Number(route.split("/")[2]),
            "Kitap bulunamadı."
        );

        // Aynı EPC tekrar gönderilirse başarılı

        if (copy.rfid_epc === epc) {

            return expandCopy(copy, data);
        }

        // Ödünçteki kitabın EPC'si değiştirilemez

        if (activeLoan(data, copy.id)) {

            apiError(
                409,
                "Ödünçteki kitabın RFID etiketi değiştirilemez."
            );
        }

        // EPC benzersizlik kontrolü

        const duplicate = data.copies.some(

            item =>
                item.id !== copy.id &&
                item.rfid_epc === epc
        );

        if (duplicate) {

            apiError(
                409,
                "Bu RFID etiketi başka bir kitaba ait."
            );
        }

        copy.rfid_epc = epc;

        saveData(data);

        return expandCopy(copy, data);
    }

    // Tanımlanmamış istek

    apiError(
        404,
        "Mock API: İstek bulunamadı."
    );
}
