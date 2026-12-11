
import {
    USE_MOCK,
    listMembers,
    createMember,
    updateMember,
    listLoans
} from "./api.js";

// Üye listesi ve düzenleme durumu

let allMembers = [];
let editingMemberId = null;
let busy = false;
let ready = false;
let loanRequestId = 0;

// HTML elemanlarını seçme

const memberForm = document.getElementById("member-form");
const memberList = document.getElementById("member-list");
const memberCount = document.getElementById("member-count");
const searchInput = document.getElementById("member-search");

const nameInput = document.getElementById("full-name");
const cardInput = document.getElementById("card-uid");
const activeInput = document.getElementById("is-active");

const formTitle = document.getElementById("member-form-title");
const saveButton = document.getElementById("save-member");
const cancelButton = document.getElementById("cancel-member-edit");

const formMessage = document.getElementById("form-message");
const pageStatus = document.getElementById("page-status");
const loanContainer = document.getElementById("member-loans");

// İşlem mesajları

function showMessage(message, success) {

    formMessage.textContent = message;

    formMessage.className = success
        ? "status-success"
        : "status-danger";
}

// Formu geçici olarak pasif hale getirme

function setBusy(value) {

    busy = value;

    Array.from(memberForm.elements).forEach(element => {

        element.disabled = busy || !ready;
    });

    memberList.querySelectorAll("button").forEach(button => {

        button.disabled = busy || !ready;
    });
}

// Tablo hücresi oluşturma

function addCell(row, value) {

    const cell = row.insertCell();

    cell.textContent = value ?? "—";

    return cell;
}

// İşlem butonu oluşturma

function createButton(text, action) {

    const button = document.createElement("button");

    button.type = "button";
    button.textContent = text;
    button.className = "btn-secondary";
    button.disabled = busy || !ready;

    button.addEventListener("click", action);

    return button;
}

// Üye listesini ekrana yazdırma

function renderMembers(members) {

    memberList.replaceChildren();

    memberCount.textContent =
        members.length + " üye bulundu.";

    if (members.length === 0) {

        const row = memberList.insertRow();
        const cell = row.insertCell();

        cell.colSpan = 5;
        cell.textContent = "Üye bulunamadı.";

        return;
    }

    members.forEach(member => {

        const row = memberList.insertRow();

        addCell(row, member.id);
        addCell(row, member.full_name);
        addCell(row, member.card_uid);

        const status = addCell(
            row,
            member.is_active ? "Aktif" : "Pasif"
        );

        status.className = member.is_active
            ? "status-success"
            : "status-danger";

        const actions = row.insertCell();

        const group = document.createElement("div");

        group.className = "action-buttons";

        group.appendChild(
            createButton("Düzenle", () => {
                editMember(member);
            })
        );

        group.appendChild(
            createButton("Ödünçler", () => {
                showMemberLoans(member);
            })
        );

        actions.appendChild(group);
    });
}

// Üye arama

function filterMembers() {

    if (!ready) {
        return;
    }

    const search = searchInput.value.trim();

    const filtered = allMembers.filter(member => {

        return member.full_name
            .toLocaleLowerCase("tr-TR")
            .includes(search.toLocaleLowerCase("tr-TR"))

            || member.card_uid
            .toLowerCase()
            .includes(search.toLowerCase());
    });

    renderMembers(filtered);
}

// API'den üyeleri alma

async function loadMembers() {

    allMembers = await listMembers();

    ready = true;

    filterMembers();

    pageStatus.textContent = USE_MOCK
        ? "Geliştirme modu — Örnek veriler"
        : "Üye listesi güncellendi.";
}

// Üye bilgilerini düzenleme

function editMember(member) {

    if (busy || !ready) {
        return;
    }

    editingMemberId = member.id;

    nameInput.value = member.full_name;
    cardInput.value = member.card_uid;
    activeInput.checked = member.is_active;

    formTitle.textContent = "Üye Düzenle";
    saveButton.textContent = "Değişiklikleri Kaydet";

    cancelButton.hidden = false;

    formMessage.textContent = "";

    nameInput.focus();
}

// Formu temizleme

function resetForm() {

    memberForm.reset();

    editingMemberId = null;

    formTitle.textContent = "Yeni Üye Ekle";
    saveButton.textContent = "Üye Ekle";
    cancelButton.hidden = true;

    activeInput.checked = true;
}

// Üye ekleme ve güncelleme

memberForm.addEventListener("submit", async event => {

    event.preventDefault();

    if (busy || !ready) {
        return;
    }

    const payload = {
        full_name: nameInput.value.trim(),
        card_uid: cardInput.value.trim(),
        is_active: activeInput.checked
    };

    if (!payload.full_name || !payload.card_uid) {

        showMessage(
            "Ad soyad ve kart kodu zorunludur.",
            false
        );

        return;
    }

    setBusy(true);

    formMessage.textContent = "İşlem gerçekleştiriliyor...";
    formMessage.className = "";

    try {

        if (editingMemberId === null) {

            await createMember(payload);

            showMessage("Üye başarıyla eklendi.", true);

        } else {

            await updateMember(editingMemberId, payload);

            showMessage("Üye bilgileri güncellendi.", true);
        }

        resetForm();

        // Önceden açılan ödünç ayrıntısını temizle

        loanRequestId++;

        loanContainer.textContent =
            "Ödünçlerini görmek için bir üye seçiniz.";

        try {

            await loadMembers();

        } catch (error) {

            ready = false;

            pageStatus.textContent =
                "Kayıt başarılı ancak liste yenilenemedi. " +
                "Sayfayı yeniden yükleyiniz.";
        }

    } catch (error) {

        showMessage(error.message, false);
        if (error.status === 0) {
            ready = false;
            memberList.classList.add("stale-data");
            pageStatus.textContent = "Kayıt sonucu belirsiz. Sayfayı yeniden yükleyip listeyi kontrol ediniz.";
        }

    } finally {

        setBusy(false);
    }
});

// Üyenin aktif ödünçlerini görüntüleme

async function showMemberLoans(member) {

    const requestId = ++loanRequestId;

    loanContainer.textContent = "Ödünçler yükleniyor...";

    try {

        const loans = await listLoans();

        if (requestId !== loanRequestId) {
            return;
        }

        const activeLoans = loans.filter(loan => {

            return loan.member_id === member.id &&
                   loan.returned_at === null;
        });

        loanContainer.replaceChildren();

        const heading = document.createElement("h3");

        heading.textContent = member.full_name;

        loanContainer.appendChild(heading);

        if (activeLoans.length === 0) {

            const message = document.createElement("p");

            message.textContent =
                "Bu üyenin aktif ödünç kaydı bulunmuyor.";

            loanContainer.appendChild(message);

            return;
        }

        activeLoans.forEach(loan => {

            const item = document.createElement("div");

            item.className = "loan-item";

            const title = document.createElement("strong");

            title.textContent =
                loan.book_title ?? "Bilinmeyen kitap";

            const barcode = document.createElement("p");

            barcode.textContent =
                "Barkod: " + (loan.barcode ?? "—");

            const dueDate = document.createElement("p");

            dueDate.textContent =
                "Son iade tarihi: " +
                new Date(loan.due_at).toLocaleString("tr-TR");

            item.append(title, barcode, dueDate);

            loanContainer.appendChild(item);
        });

    } catch (error) {

        if (requestId === loanRequestId) {

            loanContainer.textContent =
                "Ödünçler alınamadı: " + error.message;
        }
    }
}

// Düzenlemeyi iptal etme

cancelButton.addEventListener("click", () => {

    resetForm();

    formMessage.textContent = "";
});

// Arama işlemini dinleme

searchInput.addEventListener("input", filterMembers);

// Sayfanın ilk açılışı

async function initialize() {

    setBusy(true);

    try {

        await loadMembers();

    } catch (error) {

        pageStatus.textContent =
            "Üyeler yüklenemedi: " + error.message;

        memberList.replaceChildren();

        const row = memberList.insertRow();
        const cell = row.insertCell();

        cell.colSpan = 5;
        cell.textContent = "Veri alınamadı.";

    } finally {

        setBusy(false);
    }
}

initialize();
