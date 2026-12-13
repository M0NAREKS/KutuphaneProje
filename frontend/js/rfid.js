
import {
    USE_MOCK,
    getCopyByBarcode,
    linkRfid
} from "./api.js";

const MAX_EPC_LENGTH = 256;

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

// Sonuç mesajlarını güvenli biçimde gösterme

function showResult(element, message, status = "") {

    element.textContent = message;

    element.className = "lookup-result";

    if (status) {

        element.classList.add(status);
    }
}

// EPC kodunu standart biçime dönüştürme

function normalizeEpc(value) {

    return value.trim().toUpperCase();
}

// EPC karakterlerini doğrulama

function isValidEpc(value) {

    return /^[0-9A-F]+$/.test(value);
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

    const loanStatus = copy.is_borrowed
        ? "Ödünçte"
        : "Mevcut";

    let message =

        "Kitap: " + copy.title + "\n" +
        "Yazar: " + copy.author + "\n" +
        "Kopya ID: " + copy.id + "\n" +
        "Barkod: " + copy.barcode + "\n" +
        "RFID EPC: " + epc + "\n" +
        "Kitap durumu: " + loanStatus;

    // Ödünçteki kitaplar için bilgilendirme

    if (copy.is_borrowed) {

        message +=
            "\n\nUyarı: Ödünçteki kitabın RFID etiketi değiştirilemez." +
            "\nMevcut EPC tekrar gönderilebilir.";
    }

    // Eski mock kayıtlarında geçersiz EPC varsa uyar

    const hasInvalidEpc =
        copy.rfid_epc &&
        !isValidEpc(
            normalizeEpc(copy.rfid_epc)
        );

    if (hasInvalidEpc) {

        message +=
            "\n\nUyarı: Mevcut RFID kodu geçersiz. " +
            "Geçerli bir EPC ile güncellenmelidir.";
    }

    const status =
        copy.is_borrowed ||
        !copy.rfid_epc ||
        hasInvalidEpc
            ? "status-warning"
            : "status-success";

    showResult(
        copyResult,
        message,
        status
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

    const epc = normalizeEpc(epcInput.value);

    // Boş EPC kontrolü

    if (!epc) {

        showResult(
            rfidResult,
            "RFID kodu boş bırakılamaz.",
            "status-danger"
        );

        return;
    }

    if (epc.length > MAX_EPC_LENGTH) {
        showResult(
            rfidResult,
            `RFID EPC en fazla ${MAX_EPC_LENGTH} karakter içerebilir.`,
            "status-danger"
        );
        return;
    }

    // Geçersiz karakter kontrolü

    if (!isValidEpc(epc)) {

        showResult(
            rfidResult,
            "RFID EPC yalnızca 0-9 ve A-F karakterlerinden oluşmalıdır.",
            "status-danger"
        );

        return;
    }

    // Mevcut EPC ile aynı mı?

    const sameEpc =
        selectedCopy.rfid_epc === epc;

    epcInput.value = epc;

    setBusy(true);

    showResult(
        rfidResult,
        "RFID eşleştirme isteği gönderiliyor..."
    );

    try {

        // Nihai kararı API verir

        const updatedCopy = await linkRfid(
            selectedCopy.id,
            {
                rfid_epc: epc
            }
        );

        selectedCopy = updatedCopy;

        epcInput.value =
            updatedCopy.rfid_epc ?? "";

        renderCopy(updatedCopy);

        if (sameEpc) {

            showResult(
                rfidResult,
                "Mevcut EPC başarıyla doğrulandı.",
                "status-success"
            );

        } else {

            showResult(
                rfidResult,
                "RFID etiketi başarıyla eşleştirildi.",
                "status-success"
            );
        }

    } catch (error) {

        if (error.status === 409) {

            showResult(
                rfidResult,
                "RFID eşleştirme çakışması: " +
                error.message,
                "status-danger"
            );

        } else {

            showResult(
                rfidResult,
                "Eşleştirme başarısız: " +
                error.message,
                "status-danger"
            );
        }

        console.error(error);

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

// EPC değiştiğinde giriş kontrolü

epcInput.addEventListener("input", () => {

    const epc = normalizeEpc(epcInput.value);

    if (epc && !isValidEpc(epc)) {

        showResult(
            rfidResult,
            "RFID kodunda geçersiz karakter bulunuyor.",
            "status-danger"
        );

    } else if (
        selectedCopy?.is_borrowed &&
        epc &&
        epc !== selectedCopy.rfid_epc
    ) {

        showResult(
            rfidResult,
            "Uyarı: Kitap ödünçte. RFID değişikliği API tarafından reddedilebilir.",
            "status-warning"
        );

    } else {

        showResult(rfidResult, "");
    }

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
