console.log("JavaScript file is connected!");

function searchPatients() {

    // Get the search input
    let input = document.getElementById("patientSearch");

    // Get the search text
    let filter = input.value.toLowerCase().trim();

    // Get the patient table
    let table = document.getElementById("patientTable");

    // Get all patient rows
    let rows = table.getElementsByTagName("tr");

    // Search through each patient
    for (let i = 0; i < rows.length; i++) {

        let patientDetails = rows[i].textContent.toLowerCase();

        if (patientDetails.includes(filter)) {
            rows[i].style.display = "";
        } else {
            rows[i].style.display = "none";
        }
    }
}


// Patient photo preview
const photoInput = document.getElementById("patientPhoto");

if (photoInput) {

    photoInput.addEventListener("change", function () {

        const file = this.files[0];
        const preview = document.getElementById("patientPhotoPreview");

        if (file && file.type.startsWith("image/")) {
            preview.src = URL.createObjectURL(file);
            preview.style.display = "block";
        } else {
            preview.src = "";
            preview.style.display = "none";
        }
    });
}


// Patient registration form
const patientForm = document.getElementById("patientForm");

if (patientForm) {

    patientForm.addEventListener("submit", function(event) {

        event.preventDefault();

        alert("Patient registered successfully!");

        patientForm.reset();

        const preview = document.getElementById("patientPhotoPreview");

        if (preview) {
            preview.src = "";
            preview.style.display = "none";
        }

    });

}
// Flatpickr Datepicker for Date of Birth
const dobInput = document.getElementById("dob");

if (dobInput && typeof flatpickr !== "undefined") {
    flatpickr(dobInput, {
        dateFormat: "Y-m-d"
    });
}
// Delete Patient
const deleteButtons = document.querySelectorAll(".delete-patient-btn");

deleteButtons.forEach(function(button) {

    button.addEventListener("click", function() {

        const confirmation = confirm(
            "Are you sure you want to delete this patient?"
        );

        if (confirmation) {

            const patientRow = this.closest("tr");

            patientRow.remove();

            alert("Patient record deleted successfully!");

        }

    });

});