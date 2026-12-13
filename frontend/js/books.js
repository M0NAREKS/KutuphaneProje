
import {
    USE_MOCK,
    listBooks,
    listCopies,
    createBook,
    createCopy,
    updateBook
} from "./api.js";

import {
    addCell
} from "./app.js";

// Kitap ve kopya listeleri

let allBooks = [];
let allCopies = [];
let editingBookId = null;

let busy = false;
let ready = false;

// HTML elemanlarını seçme

const bookList = document.getElementById("book-list");
const searchInput = document.getElementById("book-search");
const bookCount = document.getElementById("book-count");
const pageStatus = document.getElementById("page-status");

const bookForm = document.getElementById("book-form");
const copyForm = document.getElementById("copy-form");

const bookSelect = document.getElementById("book-select");
const formMessage = document.getElementById("form-message");

const titleInput = document.getElementById("book-title");
const authorInput = document.getElementById("book-author");
const isbnInput = document.getElementById("book-isbn");

const barcodeInput = document.getElementById("copy-barcode");

const saveBookButton = document.getElementById("save-book");
const cancelButton = document.getElementById("cancel-edit");
const editButton = document.getElementById("edit-book");

const formTitle = document.getElementById("book-form-title");

// Formları geçici olarak pasif hale getirme

function setBusy(value) {

    busy = value;

    [bookForm, copyForm].forEach(form => {

        Array.from(form.elements).forEach(element => {

            element.disabled = busy || !ready;
        });
    });

    searchInput.disabled = busy || !ready;
}

// Sayfanın durum mesajını gösterme

function showPageStatus(message, status = "") {

    pageStatus.textContent = message;
    pageStatus.className = status;
}

// Başarı ve hata mesajları

function showMessage(message, success) {

    formMessage.textContent = message;

    formMessage.className = success
        ? "status-success"
        : "status-danger";
}

// Tablo durum mesajı oluşturma

function showTableMessage(message) {

    bookList.replaceChildren();

    const row = bookList.insertRow();
    const cell = row.insertCell();

    cell.colSpan = 8;
    cell.textContent = message;
}

// Kitap kopyalarını tabloya yazdırma

function renderBooks(copies) {

    bookList.replaceChildren();

    bookCount.textContent =
        copies.length + " kitap kopyası bulundu.";

    // Boş liste kontrolü

    if (copies.length === 0) {

        showTableMessage(
            "Aramaya uygun kitap kopyası bulunamadı."
        );

        return;
    }

    copies.forEach(copy => {

        const row = bookList.insertRow();

        addCell(row, copy.id);
        addCell(row, copy.title);
        addCell(row, copy.author);
        addCell(row, copy.isbn);
        addCell(row, copy.barcode);

        // RFID EPC

        const epcCell = addCell(
            row,
            copy.rfid_epc
        );

        epcCell.className = "epc-cell";

        // Ödünç durumu sunucudan alınır

        let loanStatus = "Bilinmiyor";
        let statusClass = "status-neutral";

        if (copy.is_borrowed === true) {

            loanStatus = "Ödünçte";
            statusClass = "status-warning";

        } else if (copy.is_borrowed === false) {

            loanStatus = "Mevcut";
            statusClass = "status-success";
        }

        const status = addCell(
            row,
            loanStatus
        );

        status.className = statusClass;

        // RFID eşleştirme bağlantısı

        const actions = row.insertCell();

        const link = document.createElement("a");

        link.className = "btn-link";

        link.textContent = copy.rfid_epc
            ? "RFID Düzenle"
            : "RFID Eşleştir";

        link.href =
            "rfid.html?barcode=" +
            encodeURIComponent(copy.barcode);

        actions.appendChild(link);
    });
}

// Kitap adı ve barkod ile arama

function filterBooks() {

    if (!ready) {
        return;
    }

    const search = searchInput.value.trim();

    const titleSearch =
        search.toLocaleLowerCase("tr-TR");

    const barcodeSearch =
        search.toLowerCase();

    const filtered = allCopies.filter(copy => {

        const title = String(
            copy.title ?? ""
        ).toLocaleLowerCase("tr-TR");

        const barcode = String(
            copy.barcode ?? ""
        ).toLowerCase();

        return title.includes(titleSearch) ||
            barcode.includes(barcodeSearch);
    });

    renderBooks(filtered);
}

// Açılır kitap listesini doldurma

function renderBookOptions(selectedId) {

    bookSelect.replaceChildren();

    const placeholder = document.createElement("option");

    placeholder.value = "";
    placeholder.textContent = "Kitap seçiniz";

    bookSelect.appendChild(placeholder);

    allBooks.forEach(book => {

        const option = document.createElement("option");

        option.value = book.id;

        option.textContent =
            book.title + " — " + book.author;

        bookSelect.appendChild(option);
    });

    bookSelect.value =
        String(selectedId ?? "");
}

// API'den verileri yükleme

async function loadBooks(
    selectedId = bookSelect.value
) {

    showPageStatus(
        "Kitap bilgileri yükleniyor..."
    );

    const [books, copies] = await Promise.all([
        listBooks(),
        listCopies()
    ]);

    // API yanıtlarının biçimini kontrol et

    if (
        !Array.isArray(books) ||
        !Array.isArray(copies)
    ) {

        throw new Error(
            "Sunucudan geçersiz kitap listesi alındı."
        );
    }

    allBooks = books;
    allCopies = copies;

    ready = true;

    renderBookOptions(selectedId);

    filterBooks();

    // Eski veri işaretini kaldır

    bookList.classList.remove("stale-data");

    // Yükleme tamamlandığında durum mesajını değiştir

    showPageStatus(

        USE_MOCK
            ? "Geliştirme modu — Kitap bilgileri yüklendi."
            : "Kitap bilgileri başarıyla güncellendi.",

        "status-success"
    );
}

// Kitap formunu başlangıç haline döndürme

function resetBookForm() {

    bookForm.reset();

    editingBookId = null;

    formTitle.textContent =
        "Yeni Kitap Ekle";

    saveBookButton.textContent =
        "Kitap Ekle";

    cancelButton.hidden = true;
}

// Ortak kayıt işlemi

async function runMutation(action) {

    if (busy || !ready) {
        return;
    }

    setBusy(true);

    formMessage.textContent =
        "İşlem gerçekleştiriliyor...";

    formMessage.className = "";

    try {

        const result = await action();

        showMessage(
            result.message,
            true
        );

        // Başarılı işlemden sonra listeyi yenile

        try {

            await loadBooks(
                result.selectedId
            );

        } catch (error) {

            ready = false;

            bookList.classList.add("stale-data");

            bookCount.textContent =
                "Son yüklenen liste — Güncel olmayabilir.";

            showPageStatus(

                "Kayıt başarılı ancak liste yenilenemedi. " +
                "Gösterilen bilgiler eski olabilir. " +
                "Sayfayı yeniden yükleyiniz.",

                "status-warning"
            );

            console.error(error);
        }

    } catch (error) {

        showMessage(
            error.message,
            false
        );

        if (error.status === 0) {
            ready = false;
            bookList.classList.add("stale-data");
            showPageStatus(
                "Kayıt sonucu belirsiz. Sayfayı yeniden yükleyip listeyi kontrol ediniz.",
                "status-warning"
            );
        }

        console.error(error);

    } finally {

        setBusy(false);
    }
}

// Yeni kitap ekleme veya düzenleme

bookForm.addEventListener("submit", async event => {

    event.preventDefault();

    if (busy || !ready) {
        return;
    }

    const payload = {

        title: titleInput.value.trim(),

        author: authorInput.value.trim(),

        isbn: isbnInput.value.trim() || null
    };

    // Zorunlu alanları kontrol et

    if (!payload.title || !payload.author) {

        showMessage(
            "Kitap adı ve yazar boş bırakılamaz.",
            false
        );

        return;
    }

    await runMutation(async () => {

        const isEditing =
            editingBookId !== null;

        const book = isEditing

            ? await updateBook(
                editingBookId,
                payload
            )

            : await createBook(payload);

        resetBookForm();

        return {

            selectedId: book.id,

            message: isEditing

                ? "Kitap başarıyla güncellendi."

                : "Kitap kaydı oluşturuldu. Fiziksel kopya ekleyebilirsiniz."
        };
    });
});

// Fiziksel kopya ekleme

copyForm.addEventListener("submit", async event => {

    event.preventDefault();

    if (busy || !ready) {
        return;
    }

    const payload = {

        book_id: Number(bookSelect.value),

        barcode: barcodeInput.value.trim()
    };

    // Kitap kimliği ve barkod kontrolü

    if (
        !Number.isInteger(payload.book_id) ||
        payload.book_id <= 0 ||
        !payload.barcode
    ) {

        showMessage(
            "Kitap seçiniz ve barkod giriniz.",
            false
        );

        return;
    }

    await runMutation(async () => {

        await createCopy(payload);

        barcodeInput.value = "";

        return {

            selectedId: payload.book_id,

            message:
                "Fiziksel kopya başarıyla eklendi."
        };
    });
});

// Seçili kitabı düzenleme

editButton.addEventListener("click", () => {

    if (busy || !ready) {
        return;
    }

    const id = Number(bookSelect.value);

    const book = allBooks.find(
        item => item.id === id
    );

    if (!book) {

        showMessage(
            "Düzenlemek için bir kitap seçiniz.",
            false
        );

        return;
    }

    editingBookId = book.id;

    titleInput.value = book.title;
    authorInput.value = book.author;
    isbnInput.value = book.isbn ?? "";

    formTitle.textContent =
        "Kitap Düzenle";

    saveBookButton.textContent =
        "Değişiklikleri Kaydet";

    cancelButton.hidden = false;

    formMessage.textContent = "";
    formMessage.className = "";

    titleInput.focus();
});

// Düzenlemeyi iptal etme

cancelButton.addEventListener("click", () => {

    if (busy) {
        return;
    }

    resetBookForm();

    formMessage.textContent = "";
    formMessage.className = "";
});

// Arama kutusunu dinleme

searchInput.addEventListener(
    "input",
    filterBooks
);

// Sayfanın ilk açılışı

async function initialize() {

    setBusy(true);

    bookCount.textContent =
        "Kitaplar yükleniyor...";

    showTableMessage(
        "Kitap bilgileri alınıyor..."
    );

    try {

        await loadBooks();

    } catch (error) {

        ready = false;

        showPageStatus(

            "Kitaplar yüklenemedi: " +
            error.message,

            "status-danger"
        );

        bookCount.textContent =
            "Kitap listesi alınamadı.";

        showTableMessage(
            "Veri alınamadı. Sayfayı yeniden yükleyiniz."
        );

        console.error(error);

    } finally {

        setBusy(false);
    }
}

initialize();
