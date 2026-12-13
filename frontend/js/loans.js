
import {
    USE_MOCK,
    getMemberByCard,
    getCopyByBarcode,
    borrowBook
} from "./api.js";

// Seçilen üye ve kitap

let selectedMember = null;
let selectedCopy = null;
let busy = false;

// HTML elemanlarını seçme

const memberForm =
    document.getElementById("member-lookup-form");

const copyForm =
    document.getElementById("copy-lookup-form");

const memberInput =
    document.getElementById("member-card");

const barcodeInput =
    document.getElementById("book-barcode");

const memberResult =
    document.getElementById("member-result");

const copyResult =
    document.getElementById("copy-result");

const borrowButton =
    document.getElementById("borrow-button");

const clearButton =
    document.getElementById("clear-button");

const borrowResult =
    document.getElementById("borrow-result");

const borrowSummary =
    document.getElementById("borrow-summary");

const pageStatus =
    document.getElementById("page-status");

// Çalışma modunu gösterme

pageStatus.textContent = USE_MOCK
    ? "Geliştirme modu — Örnek veriler"
    : "Gerçek API modu";

// Sonuç mesajlarını gösterme

function showResult(element, message, status = "") {

    element.textContent = message;

    element.className = "lookup-result";

    if (status) {
        element.classList.add(status);
    }
}

// Ödünç butonunun durumunu güncelleme

function updateBorrowButton() {

    const canBorrow =
        selectedMember !== null &&
        selectedMember.is_active === true &&
        selectedCopy !== null &&
        selectedCopy.is_borrowed === false;

    borrowButton.disabled = busy || !canBorrow;

    if (selectedMember && selectedCopy) {

        borrowSummary.textContent =
            selectedMember.full_name + " — " +
            selectedCopy.title;

    } else {

        borrowSummary.textContent =
            "Önce üye ve kitap bilgilerini sorgulayınız.";
    }
}

// İşlem sırasında formları pasif yapma

function setBusy(value) {

    busy = value;

    [memberForm, copyForm].forEach(form => {

        Array.from(form.elements).forEach(element => {

            element.disabled = busy;
        });
    });

    clearButton.disabled = busy;

    updateBorrowButton();
}

// Üye sorgulama

memberForm.addEventListener("submit", async event => {

    event.preventDefault();

    if (busy) {
        return;
    }

    selectedMember = null;

    const uid = memberInput.value.trim();

    if (!uid) {

        showResult(
            memberResult,
            "Kart kodu giriniz.",
            "status-danger"
        );

        updateBorrowButton();
        return;
    }

    setBusy(true);

    showResult(memberResult, "Üye sorgulanıyor...");
    showResult(borrowResult, "");

    try {

        selectedMember = await getMemberByCard(uid);

        const status = selectedMember.is_active
            ? "Aktif üye"
            : "Pasif üye — Ödünç verilemez.";

        showResult(
            memberResult,
            selectedMember.full_name + " — " + status,
            selectedMember.is_active
                ? "status-success"
                : "status-danger"
        );

    } catch (error) {

        selectedMember = null;

        showResult(
            memberResult,
            error.message,
            "status-danger"
        );

    } finally {

        setBusy(false);
    }
});

// Kitap sorgulama

copyForm.addEventListener("submit", async event => {

    event.preventDefault();

    if (busy) {
        return;
    }

    selectedCopy = null;

    const barcode = barcodeInput.value.trim();

    if (!barcode) {

        showResult(
            copyResult,
            "Kitap barkodu giriniz.",
            "status-danger"
        );

        updateBorrowButton();
        return;
    }

    setBusy(true);

    showResult(copyResult, "Kitap sorgulanıyor...");
    showResult(borrowResult, "");

    try {

        selectedCopy = await getCopyByBarcode(barcode);

        const status = selectedCopy.is_borrowed
            ? "Kitap zaten ödünçte."
            : "Kitap ödünç verilebilir.";

        showResult(
            copyResult,
            selectedCopy.title + " — " + status,
            selectedCopy.is_borrowed
                ? "status-warning"
                : "status-success"
        );

    } catch (error) {

        selectedCopy = null;

        showResult(
            copyResult,
            error.message,
            "status-danger"
        );

    } finally {

        setBusy(false);
    }
});

// Kart kodu değişirse eski üye seçimini iptal et

memberInput.addEventListener("input", () => {

    selectedMember = null;

    showResult(memberResult, "Üyeyi yeniden sorgulayınız.");
    showResult(borrowResult, "");

    updateBorrowButton();
});

// Barkod değişirse eski kitap seçimini iptal et

barcodeInput.addEventListener("input", () => {

    selectedCopy = null;

    showResult(copyResult, "Kitabı yeniden sorgulayınız.");
    showResult(borrowResult, "");

    updateBorrowButton();
});

// Ödünç verme işlemi

borrowButton.addEventListener("click", async () => {

    if (
        busy ||
        !selectedMember ||
        !selectedMember.is_active ||
        !selectedCopy ||
        selectedCopy.is_borrowed
    ) {
        return;
    }

    setBusy(true);

    showResult(
        borrowResult,
        "Ödünç işlemi gerçekleştiriliyor..."
    );

    try {

        const loan = await borrowBook({

            member_id: selectedMember.id,
            copy_id: selectedCopy.id

        });

        const dueDate = new Date(
            loan.due_at
        ).toLocaleString("tr-TR");

        showResult(
            borrowResult,
            "Kitap başarıyla ödünç verildi.\n" +
            "Son iade tarihi: " + dueDate,
            "status-success"
        );

        const barcode = selectedCopy.barcode;

        // Aynı kitabın tekrar gönderilmesini önle

        selectedCopy = null;

        try {

            selectedCopy =
                await getCopyByBarcode(barcode);

            showResult(
                copyResult,
                selectedCopy.title +
                (selectedCopy.is_borrowed
                    ? " — Ödünçte"
                    : " — Mevcut"),
                selectedCopy.is_borrowed
                    ? "status-warning"
                    : "status-success"
            );

        } catch (error) {

            showResult(
                copyResult,
                "Ödünç kaydedildi ancak kitap bilgisi yenilenemedi.",
                "status-warning"
            );
        }

    } catch (error) {

        showResult(
            borrowResult,
            "İşlem başarısız: " + error.message +
            " Üye ve kitabı yeniden sorgulayınız.",
            "status-danger"
        );

        selectedMember = null;
        selectedCopy = null;

        showResult(memberResult, "Üyeyi yeniden sorgulayınız.");
        showResult(copyResult, "Kitabı yeniden sorgulayınız.");

    } finally {

        setBusy(false);
    }
});

// İşlemi temizleme

clearButton.addEventListener("click", () => {

    if (busy) {
        return;
    }

    memberForm.reset();
    copyForm.reset();

    selectedMember = null;
    selectedCopy = null;

    showResult(memberResult, "Henüz üye seçilmedi.");
    showResult(copyResult, "Henüz kitap seçilmedi.");
    showResult(borrowResult, "");

    updateBorrowButton();

    memberInput.focus();
});

updateBorrowButton();
