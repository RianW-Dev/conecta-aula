document.addEventListener("DOMContentLoaded", function () {
    const professorCard = document.getElementById("professor-card");
    const studentCard = document.getElementById("student-card");
    const formTitle = document.getElementById("form-title");

    if (professorCard && studentCard && formTitle) {
        professorCard.addEventListener("click", function () {
            studentCard.classList.remove("selected");
            professorCard.classList.add("selected");
            formTitle.textContent = "Faça seu login como professor";
        });

        studentCard.addEventListener("click", function () {
            professorCard.classList.remove("selected");
            studentCard.classList.add("selected");
            formTitle.textContent = "Faça seu login";
        });
    }

    const registrationForm = document.querySelector("form[data-password-confirm]");
    if (registrationForm) {
        registrationForm.addEventListener("submit", function (event) {
            const password = document.getElementById("password");
            const confirmation = document.getElementById("confirm_password");
            if (password && confirmation && password.value !== confirmation.value) {
                event.preventDefault();
                window.alert("As senhas não conferem. Por favor, verifique.");
                confirmation.focus();
            }
        });
    }
});

document.addEventListener("focusin", function (event) {
    if (event.target.matches(".form-input, .form-select, .form-textarea")) {
        event.target.style.transform = "translateY(-1px)";
    }
});

document.addEventListener("focusout", function (event) {
    if (event.target.matches(".form-input, .form-select, .form-textarea")) {
        event.target.style.transform = "translateY(0)";
    }
});

document.addEventListener("submit", function (event) {
    const form = event.target;
    const trigger = event.submitter && event.submitter.dataset.confirm
        ? event.submitter
        : form;
    if (trigger.dataset.confirm && !window.confirm(trigger.dataset.confirm)) {
        event.preventDefault();
    }
});
