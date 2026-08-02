# Alloy Integration Notes

## Why `/parameters` came first

The written assignment described the desired applicant experience, but the
configured Sandbox workflow determines the payload it can actually evaluate.
Querying `/v1/parameters/` before implementing `/v1/evaluations/` provided an
authoritative, workflow-specific contract and reduced trial-and-error against
the evaluation endpoint.

The response clarified:

- exact Alloy field names and expected types;
- fields marked required by the live workflow;
- optional fields the application could safely omit; and
- format constraints, including the nine-digit SSN pattern.

`check_parameters.py` preserves this discovery step as a repeatable utility.
The generated `parameters.json` is a schema snapshot, not runtime configuration;
if the workflow changes, the endpoint should be queried again and the mapping
reviewed.

## Phone-number discrepancy

The assignment requested name, address, SSN, email, and date of birth. The live
workflow's `/parameters` response additionally marked `phone_number` as required.
Submitting only the written fields would therefore return a request for more
data instead of a final decision.

The implementation treats the live workflow schema as the source of truth for
request construction while preserving the assignment as the source of truth for
the overall experience. A required US phone-number field was added to the form,
client validation, server validation, and Alloy payload. This is an important
customer-facing integration lesson: documentation and tenant configuration can
diverge, so both should be reconciled explicitly rather than guessed at.

## Field mapping decisions

| Application field | Alloy parameter | Normalization |
|---|---|---|
| First name | `name_first` | Trim whitespace |
| Last name | `name_last` | Trim whitespace |
| Address line 1 | `address_line_1` | Trim whitespace |
| Address line 2 | `address_line_2` | Omit when blank |
| City | `address_city` | Trim whitespace |
| State | `address_state` | Uppercase two-letter code |
| ZIP code | `address_postal_code` | Five digits or ZIP+4 |
| Country | `address_country_code` | Fixed to uppercase `US` |
| SSN | `document_ssn` | Remove non-digits; require nine digits |
| Email | `email_address` | Trim whitespace and validate basic structure |
| Date of birth | `birth_date` | ISO `YYYY-MM-DD`; must be in the past |
| Phone | `phone_number` | Remove non-digits; require ten digits |

The form uses applicant-friendly names while `build_alloy_payload()` owns the
external-contract mapping. Keeping that boundary explicit makes workflow changes
easier to review without coupling Alloy terminology to every UI element.

## Validation strategy

Validation is intentionally layered:

1. HTML attributes provide native semantics and mobile keyboard hints.
2. Vanilla JavaScript provides immediate field-level feedback, normalization,
   focus management, and a submission loading state.
3. Flask repeats all authoritative checks because browser validation can be
   bypassed.
4. Alloy remains the final authority on whether the workflow has enough data and
   which decision it returns.

The server never logs the payload, SSN, email, phone number, credentials, or full
API response. Applicant-facing errors avoid infrastructure details, while logs
record the failure category, HTTP status, field names (when Alloy asks for
additional parameters), and whether a reference token was returned.

## Response and error handling

- `201`: read `summary.outcome` and map Approved, Manual Review, Deny, or Denied
  to a dedicated outcome page.
- `200`: treat the evaluation as incomplete and show the additional parameter
  names returned in `required`.
- Timeout: return a friendly retry message and `504`.
- Connection/request failure: return `502` without exposing exception details.
- Missing credentials: return `503` and log a configuration error.
- Non-JSON or structurally invalid JSON: return `502` and log response metadata.
- Other Alloy status: return a neutral service error and log status/error type.
- Unknown outcome: retain the evaluation reference, return `502`, and avoid
  incorrectly presenting a decision.

The request uses separate connect and read timeouts. It does not automatically
retry POST submissions, because a retry after an ambiguous network failure could
create a duplicate evaluation.

## Sandbox persona verification

| Last name | Expected outcome | Observed outcome | Result |
|---|---|---|---|
| Rabbit | Approved | Approved | Pass |
| Review | Manual Review | Manual Review | Pass |
| Deny | Denied | Denied | Pass |

## Lessons learned

- Discover the configured workflow contract before coding against assumptions.
- Treat discrepancies as integration findings to communicate, not merely errors
  to work around.
- Separate applicant language from provider-specific field names and failures.
- Validate at the browser, application, and provider boundaries for different
  reasons.
- Preserve a provider reference for support while keeping sensitive request and
  response data out of logs.
- Design ambiguous states conservatively: an unknown response should never be
  displayed as an approval or denial.
- Production readiness often comes from small operational choices—timeouts,
  health checks, structured logs, secret handling, and clear runbooks—rather
  than additional architecture.
