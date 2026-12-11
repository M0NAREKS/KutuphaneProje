
import {
    USE_MOCK,
    getCopyByBarcode,
    listLoans,
    returnBook
} from "./api.js";

// Seçili kitap ve ödünç kaydı

let selectedCopy = null;
let selectedLoan = null;
let busy = false;

// HTML elemanlarını seçme

const lookupForm =
    document.getElementById("return-lookup-form");

const barcodeInput =
    document.getElementById("return-barcode");

const copyResult =
    document.getElementById("return-copy-result");

const loanDetails =
    document.getElementById("return-loan-details");

const returnButton =
    document.getElementById("return-button");

const clearButton =
    document.getElementById("return-clear");

const returnResult =
    document.getElementById("return-result");

const returnSummary =
    document.getElementById("return-summary");

const pageStatus =
    document.getElementById("page-status");

// Çalışma modunu gösterme

pageStatus.textContent = USE_MOCK
    ? "Geliştirme modu — Örnek veriler"
    : "Gerçek API modu";

// Mesaj gösterme

function showResult(element, message, status = "") {

    element.textContent = message;

    element.className = "lookup-result";

    if (status) {
        element.classList.add(status);
    }
}

// İade butonunun durumunu güncelleme

function updateReturnButton() {

    const canReturn =
        selectedCopy !== null &&
        selectedLoan !== null;

    returnButton.disabled = busy || !canReturn;

    returnSummary.textContent = canReturn
        ? selectedCopy.title + " — " +
          selectedLoan.member_name
        : "İade edilecek kitabı sorgulayınız.";
}

// İşlem sırasında formları pasif yapma

function setBusy(value) {

    busy = value;

    Array.from(lookupForm.elements).forEach(element => {

        element.disabled = busy;
    });

    clearButton.disabled = busy;

    updateReturnButton();
}

// Bilgileri ekrana yazdırma

function addDetail(container, label, value) {

    const paragraph = document.createElement("p");

    paragraph.textContent = label + ": " + value;

    container.appendChild(paragraph);
}

// Aktif ödünç bilgilerini gösterme

function renderLoanDetails(loan) {

    loanDetails.replaceChildren();

    const item = document.createElement("div");

    item.className = "loan-item";

    const heading = document.createElement("strong");

    heading.textContent = selectedCopy.title;

    item.appendChild(heading);

    addDetail(
        item,
        "Üye",
        loan.member_name ?? "—"
    );

    addDetail(
        item,
        "Barkod",
        selectedCopy.barcode
    );

    addDetail(
        item,
        "Ödünç tarihi",
        new Date(loan.borrowed_at).toLocaleString("tr-TR")
    );

    addDetail(
        item,
        "Son iade tarihi",
        new Date(loan.due_at).toLocaleString("tr-TR")
    );

    loanDetails.appendChild(item);
}

// Eski sorgulamayı temizleme

function resetSelection() {

    selectedCopy = null;
    selectedLoan = null;

    loanDetails.textContent =
        "Henüz aktif ödünç kaydı seçilmedi.";

    updateReturnButton();
}

// Kitabı ve aktif ödünç kaydını sorgulama

lookupForm.addEventListener("submit", async event => {

    event.preventDefault();

    if (busy) {
        return;
    }

    resetSelection();

    showResult(returnResult, "");

    const barcode = barcodeInput.value.trim();

    if (!barcode) {

        showResult(
            copyResult,
            "Kitap barkodu giriniz.",
            "status-danger"
        );

        return;
    }

    setBusy(true);

    showResult(copyResult, "Kitap sorgulanıyor...");

    try {

        selectedCopy = await getCopyByBarcode(barcode);

        const loans = await listLoans();

        selectedLoan = loans.find(
            loan => loan.copy_id === selectedCopy.id &&
                    loan.returned_at === null
        ) ?? null;

        if (!selectedLoan) {

            showResult(
                copyResult,
                selectedCopy.title +
                " — Aktif ödünç kaydı bulunmuyor.",
                "status-warning"
            );

            loanDetails.textContent =
                "Bu kitap için iade işlemi yapılamaz.";

            return;
        }

        showResult(
            copyResult,
            selectedCopy.title + " — Ödünçte",
            "status-warning"
        );

        renderLoanDetails(selectedLoan);

    } catch (error) {

        resetSelection();

        showResult(
            copyResult,
            error.message,
            "status-danger"
        );

    } finally {

        setBusy(false);
    }
});

// İade işlemi

returnButton.addEventListener("click", async () => {

    if (busy || !selectedCopy || !selectedLoan) {
        return;
    }

    setBusy(true);

    showResult(
        returnResult,
        "İade işlemi gerçekleştiriliyor..."
    );

    try {

        const loan = await returnBook({

            copy_id: selectedCopy.id

        });

        const returnDate = new Date(
            loan.returned_at
        ).toLocaleString("tr-TR");

        const barcode = selectedCopy.barcode;

        showResult(
            returnResult,
            "Kitap başarıyla iade edildi.\n" +
            "İade tarihi: " + returnDate,
            "status-success"
        );

        resetSelection();

        loanDetails.textContent =
            "Aktif ödünç kaydı kapatıldı.";

        // Güncel kitap durumunu API'den al

        try {

            const updatedCopy =
                await getCopyByBarcode(barcode);

            showResult(
                copyResult,
                updatedCopy.title +
                (updatedCopy.is_borrowed
                    ? " — Ödünçte"
                    : " — Mevcut"),
                updatedCopy.is_borrowed
                    ? "status-warning"
                    : "status-success"
            );

        } catch (error) {

            showResult(
                copyResult,
                "İade kaydedildi ancak kitap durumu yenilenemedi.",
                "status-warning"
            );
        }

    } catch (error) {

        resetSelection();

        showResult(
            returnResult,
            "İade başarısız: " + error.message +
            " Kitabı yeniden sorgulayınız.",
            "status-danger"
        );

        showResult(
            copyResult,
            "Kitabı yeniden sorgulayınız."
        );

    } finally {

        setBusy(false);
    }
});

// Barkod değişirse eski sorgulamayı iptal et

barcodeInput.addEventListener("input", () => {

    resetSelection();

    showResult(copyResult, "Kitabı yeniden sorgulayınız.");

    showResult(returnResult, "");
});

// İşlemi temizleme

clearButton.addEventListener("click", () => {

    if (busy) {
        return;
    }

    lookupForm.reset();

    resetSelection();

    showResult(copyResult, "Henüz kitap sorgulanmadı.");
    showResult(returnResult, "");

    barcodeInput.focus();
});

updateReturnButton();
