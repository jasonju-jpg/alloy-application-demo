const form = document.querySelector("#application-form");
const submitButton = document.querySelector("#submit-button");
const formSummary = document.querySelector("#form-summary");

const fields = {
    "first-name": {
        message: "Enter your first name."
    },
    "last-name": {
        message: "Enter your last name."
    },
    "address-line-1": {
        message: "Enter your street address."
    },
    city: {
        message: "Enter your city."
    },
    state: {
        message: "Enter a valid two-letter state code.",
        validate: (value) => /^[A-Za-z]{2}$/.test(value)
    },
    "postal-code": {
        message: "Enter a valid 5-digit or ZIP+4 code.",
        validate: (value) => /^\d{5}(-\d{4})?$/.test(value)
    },
    "date-of-birth": {
        message: "Enter a valid date of birth.",
        validate: validateDateOfBirth
    },
    ssn: {
        message: "Enter exactly 9 digits with no dashes.",
        validate: (value) => /^\d{9}$/.test(value)
    },
    email: {
        message: "Enter a valid email address.",
        validate: (value, input) => input.validity.valid
    },
    "phone-number": {
        message: "Enter a valid 10-digit US phone number.",
        validate: (value) => /^\d{10}$/.test(value)
    }
};

function validateDateOfBirth(value) {
    if (!value) {
        return false;
    }

    const selectedDate = new Date(`${value}T00:00:00`);
    const today = new Date();

    if (Number.isNaN(selectedDate.getTime())) {
        return false;
    }

    return selectedDate < today;
}

function getErrorElement(input) {
    return document.querySelector(`#${input.id}-error`);
}

function showError(input, message) {
    const errorElement = getErrorElement(input);

    input.setAttribute("aria-invalid", "true");

    if (errorElement) {
        errorElement.textContent = message;
    }
}

function clearError(input) {
    const errorElement = getErrorElement(input);

    input.removeAttribute("aria-invalid");

    if (errorElement) {
        errorElement.textContent = "";
    }
}

function validateField(input) {
    const rule = fields[input.id];

    if (!rule) {
        return true;
    }

    const value = input.value.trim();

    let isValid = value.length > 0;

    if (isValid && rule.validate) {
        isValid = rule.validate(value, input);
    }

    if (!isValid) {
        showError(input, rule.message);
        return false;
    }

    clearError(input);
    return true;
}

function normalizeField(input) {
    if (input.id === "state") {
        input.value = input.value.trim().toUpperCase();
    }

    if (input.id === "ssn") {
        input.value = input.value.replace(/\D/g, "").slice(0, 9);
    }

    if (input.id === "phone-number") {
        input.value = input.value.replace(/\D/g, "").slice(0, 10);
    }
}

Object.keys(fields).forEach((fieldId) => {
    const input = document.querySelector(`#${fieldId}`);

    if (!input) {
        return;
    }

    input.addEventListener("input", () => {
        normalizeField(input);

        if (input.getAttribute("aria-invalid") === "true") {
            validateField(input);
        }
    });

    input.addEventListener("blur", () => {
        normalizeField(input);
        validateField(input);
    });
});

form.addEventListener("submit", (event) => {
    const validationResults = Object.keys(fields).map((fieldId) => {
        const input = document.querySelector(`#${fieldId}`);
        normalizeField(input);
        return validateField(input);
    });

    const isFormValid = validationResults.every(Boolean);

    if (!isFormValid) {
        event.preventDefault();

        formSummary.hidden = false;

        const firstInvalidField = document.querySelector(
            '[aria-invalid="true"]'
        );

        if (firstInvalidField) {
            firstInvalidField.focus();
        }

        return;
    }

    formSummary.hidden = true;
    form.setAttribute("aria-busy", "true");
    submitButton.disabled = true;
    submitButton.classList.add("is-loading");
});

window.addEventListener("pageshow", () => {
    form.removeAttribute("aria-busy");
    submitButton.disabled = false;
    submitButton.classList.remove("is-loading");
});
