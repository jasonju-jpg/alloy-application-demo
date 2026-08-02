import unittest
from unittest.mock import Mock, patch

import requests

from app import app, build_alloy_payload, validate_application


VALID_FORM = {
    "first_name": "Alex",
    "last_name": "Rabbit",
    "address_line_1": "123 Main St",
    "address_line_2": "",
    "city": "Brooklyn",
    "state": "ny",
    "postal_code": "11222",
    "country": "US",
    "ssn": "123-45-6789",
    "email": "alex@example.com",
    "date_of_birth": "1990-01-01",
    "phone_number": "(212) 555-0123",
}


def alloy_response(status_code, body):
    response = Mock()
    response.status_code = status_code
    response.json.return_value = body
    return response


class ApplicationUnitTests(unittest.TestCase):
    def test_valid_application_has_no_errors(self):
        self.assertEqual(validate_application(VALID_FORM), [])

    def test_invalid_application_reports_field_errors(self):
        invalid_form = {**VALID_FORM, "state": "New York", "phone_number": "123"}

        errors = validate_application(invalid_form)

        self.assertIn("State must be a two-letter code.", errors)
        self.assertIn("Phone number must contain exactly ten digits.", errors)

    def test_payload_maps_and_normalizes_values(self):
        payload = build_alloy_payload(VALID_FORM)

        self.assertEqual(payload["address_state"], "NY")
        self.assertEqual(payload["document_ssn"], "123456789")
        self.assertEqual(payload["phone_number"], "2125550123")
        self.assertNotIn("address_line_2", payload)


class ApplicationRouteTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()
        self.credentials = patch.dict(
            "os.environ",
            {
                "ALLOY_WORKFLOW_TOKEN": "test-token",
                "ALLOY_WORKFLOW_SECRET": "test-secret",
            },
        )
        self.credentials.start()

    def tearDown(self):
        self.credentials.stop()

    def test_form_includes_security_headers(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")

    def test_server_validation_prevents_api_call(self):
        with patch("app.requests.post") as request_post:
            response = self.client.post("/evaluate", data={})

        self.assertEqual(response.status_code, 400)
        request_post.assert_not_called()

    def test_missing_credentials_returns_service_unavailable(self):
        with patch.dict("os.environ", {}, clear=True):
            response = self.client.post("/evaluate", data=VALID_FORM)

        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Application service unavailable", response.data)

    @patch("app.requests.post")
    def test_approved_outcome(self, request_post):
        request_post.return_value = alloy_response(
            201,
            {
                "evaluation_token": "evaluation-123",
                "summary": {"outcome": "Approved"},
            },
        )

        response = self.client.post("/evaluate", data=VALID_FORM)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your account is approved", response.data)
        sent_payload = request_post.call_args.kwargs["json"]
        self.assertEqual(sent_payload["phone_number"], "2125550123")

    @patch("app.requests.post")
    def test_manual_review_and_denied_outcomes(self, request_post):
        for outcome, expected_text in (
            ("Manual Review", b"under review"),
            ("Denied", b"can\xe2\x80\x99t approve"),
        ):
            with self.subTest(outcome=outcome):
                request_post.return_value = alloy_response(
                    201,
                    {"summary": {"outcome": outcome}},
                )
                response = self.client.post("/evaluate", data=VALID_FORM)
                self.assertIn(expected_text, response.data)

    @patch("app.requests.post", side_effect=requests.Timeout)
    def test_timeout_has_friendly_error(self, _request_post):
        response = self.client.post("/evaluate", data=VALID_FORM)

        self.assertEqual(response.status_code, 504)
        self.assertIn(b"taking longer than expected", response.data)

    @patch("app.requests.post")
    def test_non_json_response_is_handled(self, request_post):
        response = Mock(status_code=502)
        response.json.side_effect = ValueError
        request_post.return_value = response

        result = self.client.post("/evaluate", data=VALID_FORM)

        self.assertEqual(result.status_code, 502)
        self.assertIn(b"Unexpected application response", result.data)

    @patch("app.requests.post")
    def test_unknown_outcome_is_not_treated_as_decision(self, request_post):
        request_post.return_value = alloy_response(
            201,
            {"summary": {"outcome": "Pending"}},
        )

        response = self.client.post("/evaluate", data=VALID_FORM)

        self.assertEqual(response.status_code, 502)
        self.assertIn(b"confirming your application status", response.data)


if __name__ == "__main__":
    unittest.main()
