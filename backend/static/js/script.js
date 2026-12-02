// MediRecord - frontend behaviour (search, photo preview, datepicker,
// password suggestion, delete confirmation). Original search / preview /
// datepicker code by the Frontend developer; the fake "submit" and "delete"
// handlers were removed because the forms now talk to the Flask backend.

// ---------- Search the patient table ----------
function searchPatients() {
    const input = document.getElementById("patientSearch");
    const table = document.getElementById("patientTable");
    if (!input || !table) return;

    const filter = input.value.toLowerCase().trim();
    const rows = table.getElementsByTagName("tr");

    for (let i = 0; i < rows.length; i++) {
        const details = rows[i].textContent.toLowerCase();
        rows[i].style.display = details.includes(filter) ? "" : "none";
    }
}

const searchBox = document.getElementById("patientSearch");
if (searchBox) {
    searchBox.addEventListener("input", searchPatients);
}

// ---------- Patient photo preview ----------
const photoInput = document.getElementById("patientPhoto");
if (photoInput) {
    photoInput.addEventListener("change", function () {
        const file = this.files[0];
        const preview = document.getElementById("patientPhotoPreview");
        if (!preview) return;

        if (file && file.type.startsWith("image/")) {
            preview.src = URL.createObjectURL(file);
            preview.style.display = "block";
        } else {
            preview.src = "";
            preview.style.display = "none";
        }
    });
}

// ---------- Flatpickr datepicker for the date of birth ----------
const dobInput = document.getElementById("dob");
if (dobInput && typeof flatpickr !== "undefined") {
    flatpickr(dobInput, {
        dateFormat: "Y-m-d",
        maxDate: "today",
        allowInput: true
    });
}

// ---------- Confirm before deleting a patient ----------
document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
        if (!confirm(form.dataset.confirm)) {
            event.preventDefault();
        }
    });
});

// ---------- Strong password suggestion (register and reset pages) ----------
const suggestButton = document.getElementById("suggestPasswordBtn");
if (suggestButton) {
    suggestButton.addEventListener("click", function () {
        const lower = "abcdefghijkmnopqrstuvwxyz";
        const upper = "ABCDEFGHJKLMNPQRSTUVWXYZ";
        const digits = "23456789";
        const symbols = "!@#$%&*?-_";
        const all = lower + upper + digits + symbols;

        function pick(chars) {
            const n = new Uint32Array(1);
            crypto.getRandomValues(n);
            return chars[n[0] % chars.length];
        }

        // One of each kind first, then fill up to 16 characters and shuffle.
        let chars = [pick(lower), pick(upper), pick(digits), pick(symbols)];
        while (chars.length < 16) chars.push(pick(all));
        for (let i = chars.length - 1; i > 0; i--) {
            const n = new Uint32Array(1);
            crypto.getRandomValues(n);
            const j = n[0] % (i + 1);
            [chars[i], chars[j]] = [chars[j], chars[i]];
        }
        const password = chars.join("");

        document.querySelectorAll("input[data-password]").forEach(function (field) {
            field.value = password;
            field.type = "text";          // show it so the doctor can copy it
        });
        const note = document.getElementById("suggestedNote");
        if (note) note.textContent = "Suggested password filled in. Copy it somewhere safe.";
    });
}
