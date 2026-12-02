
import {
    USE_MOCK,
    getCopyByBarcode,
    linkRfid
} from "./api.js";

// Seçili fiziksel kitap

let selectedCopy = null;
let busy = false;

// HTML elemanlarını seçme

const lookupForm =
    document.getElementById("rfid-lookup-form");

const rfidForm =
    document.getElementById("rfid-form");

const barcodeInput =
    document.getElementById("rfid-barcode");

const epcInput =
    document.getElementById("rfid-epc");

const saveButton =
    document.getElementById("rfid-save");

const clearButton =
    document.getElementById("rfid-clear");

const copyResult =
    document.getElementById("rfid-copy-result");

const rfidResult =
    document.getElementById("rfid-result");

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

// Form durumunu güncelleme

function updateForm() {

    epcInput.disabled = busy || !selectedCopy;

    saveButton.disabled =
        busy ||
        !selectedCopy ||
        !epcInput.value.trim();
}

// İşlem sırasında çift gönderimi engelleme

function setBusy(value) {

    busy = value;

    Array.from(lookupForm.elements).forEach(element => {

        element.disabled = busy;
    });

    clearButton.disabled = busy;

    updateForm();
}

// Kitap bilgilerini gösterme

function renderCopy(copy) {

    const epc = copy.rfid_epc ??
        "Henüz tanımlanmamış";

    showResult(
        copyResult,

        "Kitap: " + copy.title + "\n" +
        "Yazar: " + copy.author + "\n" +
        "Kopya ID: " + copy.id + "\n" +
        "Barkod: " + copy.barcode + "\n" +
        "RFID EPC: " + epc,

        copy.rfid_epc
            ? "status-success"
            : "status-warning"
    );
}

// Kitabı sorgulama

async function lookupCopy() {

    if (busy) {
        return;
    }

    selectedCopy = null;

    epcInput.value = "";

    showResult(rfidResult, "");

    const barcode = barcodeInput.value.trim();

    if (!barcode) {

        showResult(
            copyResult,
            "Kitap barkodu giriniz.",
            "status-danger"
        );

        updateForm();

        return;
    }

    setBusy(true);

    showResult(
        copyResult,
        "Kitap sorgulanıyor..."
    );

    try {

        selectedCopy =
            await getCopyByBarcode(barcode);

        renderCopy(selectedCopy);

        epcInput.value =
            selectedCopy.rfid_epc ?? "";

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

    if (selectedCopy) {
        epcInput.focus();
    }
}

// Enter veya sorgula butonuyla kitap arama

lookupForm.addEventListener("submit", event => {

    event.preventDefault();

    lookupCopy();
});

// RFID eşleştirme işlemi

rfidForm.addEventListener("submit", async event => {

    event.preventDefault();

    if (busy || !selectedCopy) {
        return;
    }

    const epc = epcInput.value
        .trim()
        .toUpperCase();

    if (!epc) {

        showResult(
            rfidResult,
            "RFID kodu boş bırakılamaz.",
            "status-danger"
        );

        return;
    }

    setBusy(true);

    showResult(
        rfidResult,
        "RFID eşleştiriliyor..."
    );

    try {

        const updatedCopy = await linkRfid(
            selectedCopy.id,
            {
                rfid_epc: epc
            }
        );

        selectedCopy = updatedCopy;

        epcInput.value = updatedCopy.rfid_epc;

        renderCopy(updatedCopy);

        showResult(
            rfidResult,
            "RFID etiketi başarıyla eşleştirildi.",
            "status-success"
        );

    } catch (error) {

        showResult(
            rfidResult,
            "Eşleştirme başarısız: " + error.message,
            "status-danger"
        );

    } finally {

        setBusy(false);
    }
});

// Barkod değişirse eski kitap seçimini iptal et

barcodeInput.addEventListener("input", () => {

    selectedCopy = null;

    epcInput.value = "";

    showResult(
        copyResult,
        "Kitabı yeniden sorgulayınız."
    );

    showResult(rfidResult, "");

    updateForm();
});

// EPC değiştiğinde butonu güncelle

epcInput.addEventListener("input", () => {

    showResult(rfidResult, "");

    updateForm();
});

// İşlemi temizleme

clearButton.addEventListener("click", () => {

    if (busy) {
        return;
    }

    lookupForm.reset();

    rfidForm.reset();

    selectedCopy = null;

    showResult(
        copyResult,
        "Henüz kitap sorgulanmadı."
    );

    showResult(rfidResult, "");

    updateForm();

    barcodeInput.focus();
});

// Sayfa açılışında form durumunu ayarla

updateForm();

// Kitaplar sayfasından gelen barkodu al

const params = new URLSearchParams(
    window.location.search
);

const incomingBarcode = params.get("barcode");

if (incomingBarcode) {

    barcodeInput.value = incomingBarcode;

    lookupCopy();
}
