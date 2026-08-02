import logging
import os
import re
from datetime import date

import requests
from dotenv import load_dotenv
from flask import Flask, render_template, request

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

ALLOY_EVALUATIONS_URL = os.getenv(
    "ALLOY_EVALUATIONS_URL",
    "https://sandbox.alloy.co/v1/evaluations/",
)
ALLOY_CONNECT_TIMEOUT = 5
ALLOY_READ_TIMEOUT = 20
ALLOY_FIELD_LABELS = {
    "email_address": "Email address",
    "address_line_1": "Address line 1",
    "address_country_code": "Country",
    "phone_number": "Phone number",
}

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


def get_alloy_credentials():
    """Read Alloy credentials from environment variables."""
    return (
        os.getenv("ALLOY_WORKFLOW_TOKEN"),
        os.getenv("ALLOY_WORKFLOW_SECRET"),
    )


def clean_digits(value):
    """Remove nonnumeric characters from an input."""
    return re.sub(r"\D", "", value or "")


def validate_application(form):
    """Validate applicant input before sending it to Alloy."""
    errors = []
    required_fields = {
        "first_name": "First name",
        "last_name": "Last name",
        "address_line_1": "Address line 1",
        "city": "City",
        "state": "State",
        "postal_code": "ZIP code",
        "country": "Country",
        "ssn": "Social Security number",
        "email": "Email address",
        "date_of_birth": "Date of birth",
        "phone_number": "Phone number",
    }

    for field_name, display_name in required_fields.items():
        if not form.get(field_name, "").strip():
            errors.append(f"{display_name} is required.")

    state = form.get("state", "").strip().upper()
    if state and not re.fullmatch(r"[A-Z]{2}", state):
        errors.append("State must be a two-letter code.")

    postal_code = form.get("postal_code", "").strip()
    if postal_code and not re.fullmatch(r"\d{5}(-\d{4})?", postal_code):
        errors.append("ZIP code must be five digits or ZIP+4.")

    ssn = clean_digits(form.get("ssn"))
    if ssn and not re.fullmatch(r"\d{9}", ssn):
        errors.append("Social Security number must contain exactly nine digits.")

    phone_number = clean_digits(form.get("phone_number"))
    if phone_number and not re.fullmatch(r"\d{10}", phone_number):
        errors.append("Phone number must contain exactly ten digits.")

    email = form.get("email", "").strip()
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errors.append("Enter a valid email address.")

    country = form.get("country", "").strip().upper()
    if country and country != "US":
        errors.append("Country must be US.")

    birth_date = form.get("date_of_birth", "").strip()
    if birth_date:
        try:
            parsed_birth_date = date.fromisoformat(birth_date)
            if parsed_birth_date >= date.today():
                errors.append("Date of birth must be in the past.")
        except ValueError:
            errors.append("Date of birth must use YYYY-MM-DD format.")

    return errors


def build_alloy_payload(form):
    """Map form fields to the exact Alloy workflow parameter names."""
    payload = {
        "name_first": form.get("first_name", "").strip(),
        "name_last": form.get("last_name", "").strip(),
        "address_line_1": form.get("address_line_1", "").strip(),
        "address_city": form.get("city", "").strip(),
        "address_state": form.get("state", "").strip().upper(),
        "address_postal_code": form.get("postal_code", "").strip(),
        "address_country_code": form.get("country", "").strip().upper(),
        "document_ssn": clean_digits(form.get("ssn")),
        "email_address": form.get("email", "").strip(),
        "birth_date": form.get("date_of_birth", "").strip(),
        "phone_number": clean_digits(form.get("phone_number")),
    }

    address_line_2 = form.get("address_line_2", "").strip()
    if address_line_2:
        payload["address_line_2"] = address_line_2

    return payload


def render_result(page_type, title, message, status_code=200, **context):
    """Render a consistent applicant-facing outcome page."""
    return render_template(
        "result.html",
        page_type=page_type,
        title=title,
        message=message,
        **context,
    ), status_code


@app.after_request
def add_security_headers(response):
    """Protect sensitive application pages from caching and embedding."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; script-src 'self'; "
        "img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; "
        "form-action 'self'"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.route("/", methods=["GET"])
def application_form():
    """Display the applicant onboarding form."""
    return render_template("index.html")


@app.route("/evaluate", methods=["POST"])
def evaluate_application():
    """Validate the form, submit it to Alloy, and display the outcome."""
    validation_errors = validate_application(request.form)
    if validation_errors:
        app.logger.info(
            "Rejected application with %s validation error(s).",
            len(validation_errors),
        )
        return render_result(
            "error",
            "We couldn’t submit your application",
            "Please return to the form and correct the highlighted information.",
            400,
            details=validation_errors,
        )

    workflow_token, workflow_secret = get_alloy_credentials()
    if not workflow_token or not workflow_secret:
        app.logger.error("Alloy credentials are missing from the environment.")
        return render_result(
            "error",
            "Application service unavailable",
            "We can’t accept applications right now. Please try again later.",
            503,
        )

    try:
        alloy_response = requests.post(
            ALLOY_EVALUATIONS_URL,
            json=build_alloy_payload(request.form),
            auth=(workflow_token, workflow_secret),
            headers={"Accept": "application/json"},
            timeout=(ALLOY_CONNECT_TIMEOUT, ALLOY_READ_TIMEOUT),
        )
    except requests.Timeout:
        app.logger.warning("Alloy evaluation request timed out.")
        return render_result(
            "error",
            "This is taking longer than expected",
            "We couldn’t complete your application. Please wait a moment and try again.",
            504,
        )
    except requests.RequestException as error:
        app.logger.error(
            "Alloy evaluation request failed: %s.",
            type(error).__name__,
        )
        return render_result(
            "error",
            "We couldn’t process your application",
            "We’re having trouble connecting to our application service. Please try again shortly.",
            502,
        )

    try:
        response_data = alloy_response.json()
    except ValueError:
        app.logger.error(
            "Alloy returned non-JSON content with HTTP status %s.",
            alloy_response.status_code,
        )
        return render_result(
            "error",
            "Unexpected application response",
            "We received an unreadable response. Please try again shortly.",
            502,
        )

    if not isinstance(response_data, dict):
        app.logger.error(
            "Alloy returned an unexpected JSON type with HTTP status %s.",
            alloy_response.status_code,
        )
        return render_result(
            "error",
            "Unexpected application response",
            "We couldn’t read your application status. Please try again shortly.",
            502,
        )

    evaluation_token = response_data.get("evaluation_token")
    app.logger.info(
        "Alloy evaluation completed with HTTP status %s; reference returned: %s.",
        alloy_response.status_code,
        bool(evaluation_token),
    )

    if alloy_response.status_code == 200:
        required_fields = response_data.get("required") or []
        field_names = [
            item.get("key", "unspecified") if isinstance(item, dict) else str(item)
            for item in required_fields
        ]
        app.logger.warning(
            "Alloy requested %s additional field(s): %s.",
            len(field_names),
            ", ".join(field_names) or "unspecified",
        )
        applicant_field_names = [
            ALLOY_FIELD_LABELS.get(
                field_name,
                field_name.replace("_", " ").title(),
            )
            for field_name in field_names
        ]
        return render_result(
            "error",
            "Additional information is required",
            "We need more information to finish your application. Please review the details and try again.",
            400,
            details=applicant_field_names,
            reference=evaluation_token,
        )

    if alloy_response.status_code != 201:
        error_data = response_data.get("error") or {}
        error_type = (
            error_data.get("type", "unknown")
            if isinstance(error_data, dict)
            else "unknown"
        )
        app.logger.error(
            "Alloy returned HTTP status %s (type: %s; reference returned: %s).",
            alloy_response.status_code,
            error_type,
            bool(evaluation_token),
        )
        return render_result(
            "error",
            "We couldn’t process your application",
            "The application service couldn’t complete your request. Please review your information and try again.",
            502,
            reference=evaluation_token,
        )

    summary = response_data.get("summary") or {}
    outcome = summary.get("outcome", "").strip() if isinstance(summary, dict) else ""
    app.logger.info("Alloy evaluation outcome: %s.", outcome or "not returned")

    outcomes = {
        "Approved": (
            "approved",
            "Your account is approved",
            "Welcome to Nickel & Dime. Your checking account application has been approved.",
        ),
        "Manual Review": (
            "review",
            "Your application is under review",
            "Thanks for applying. Our team is reviewing your information and will be in touch shortly.",
        ),
        "Deny": (
            "denied",
            "We can’t approve your application",
            "We’re unable to open an account for you at this time. Thank you for considering Nickel & Dime.",
        ),
        "Denied": (
            "denied",
            "We can’t approve your application",
            "We’re unable to open an account for you at this time. Thank you for considering Nickel & Dime.",
        ),
    }

    if outcome in outcomes:
        page_type, title, message = outcomes[outcome]
        return render_result(
            page_type,
            title,
            message,
            reference=evaluation_token,
        )

    app.logger.error("Unexpected Alloy outcome received: %r.", outcome)
    return render_result(
        "error",
        "We’re confirming your application status",
        "We received your application but couldn’t confirm its status. Please try again shortly.",
        502,
        reference=evaluation_token,
    )


@app.route("/health", methods=["GET"])
def health_check():
    """Provide a lightweight health check for hosting services."""
    return {"status": "healthy"}, 200


@app.errorhandler(413)
def request_too_large(_error):
    """Handle unexpectedly large form submissions."""
    app.logger.warning("Rejected an oversized application request.")
    return render_result(
        "error",
        "We couldn’t submit your application",
        "The submitted form was too large. Please return to the application and try again.",
        413,
    )


@app.errorhandler(500)
def internal_server_error(error):
    """Keep unexpected server failures friendly and free of internals."""
    app.logger.error("Unhandled application error: %s.", type(error).__name__)
    return render_result(
        "error",
        "Something went wrong",
        "We couldn’t complete your request. Please try again shortly.",
        500,
    )


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "").lower() == "true")
