# Nickel & Dime — Alloy Integration Demo

## Overview

Nickel & Dime is a fictional bank onboarding experience built for an Alloy
Technical Success Manager take-home assignment. Applicants submit identity and
contact information through a responsive Flask application. The backend
validates that data, maps it to the configured Alloy Sandbox workflow, and
displays an approved, manual-review, or denied outcome.

This project is intentionally small: Flask, Jinja, vanilla JavaScript, and CSS.
It emphasizes API integration, customer-facing error handling, accessibility,
and clear technical communication.

**Live demo:** [nickel-and-dime-alloy-demo.onrender.com](https://nickel-and-dime-alloy-demo.onrender.com/)

**Repository status:** Complete and deployed. The application has been verified
against the configured Alloy Sandbox workflow using the Approved, Manual Review,
and Denied assignment personas.

## Architecture

```text
Applicant
  ↓
Jinja-rendered HTML form
  ↓
Client-side validation
  ↓
Flask server-side validation and field mapping
  ↓
Alloy Sandbox /v1/evaluations/ (Basic Authentication)
  ↓
Applicant-friendly outcome page
```

The `/health` route provides a lightweight hosting health check. No applicant
data is persisted by this application.

## Setup

Prerequisites:

- Python 3.14 (the `.python-version` file documents the deployment runtime)
- Alloy Sandbox workflow credentials

Create a virtual environment and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Copy the environment-variable template and add your Sandbox credentials:

```bash
cp .env.example .env
```

Never commit `.env`; it is excluded in `.gitignore`.

## Environment variables

| Variable | Required | Description |
|---|---:|---|
| `ALLOY_WORKFLOW_TOKEN` | Yes | Alloy Sandbox workflow token used as the Basic Auth username |
| `ALLOY_WORKFLOW_SECRET` | Yes | Alloy Sandbox workflow secret used as the Basic Auth password |
| `ALLOY_EVALUATIONS_URL` | No | Evaluation endpoint override; defaults to Alloy Sandbox |
| `LOG_LEVEL` | No | Python logging level; defaults to `INFO` |
| `FLASK_DEBUG` | No | Set to `true` only for local debugging; never enable in production |

## Running locally

With the virtual environment active and `.env` configured:

```bash
flask --app app run --debug
```

Open `http://127.0.0.1:5000`. To verify the service without submitting an
application, visit `http://127.0.0.1:5000/health`.

Run the automated tests with:

```bash
python -m unittest discover -s tests -v
```

The optional `check_parameters.py` utility queries the workflow's `/parameters`
endpoint and writes the response to `parameters.json`. Treat the result as a
workflow-schema snapshot, review it before committing, and never include
credentials or real applicant data.

## Sandbox personas

The configured Sandbox workflow was verified with these assignment personas:

| Last name | Expected result |
|---|---|
| `Rabbit` | Approved |
| `Review` | Manual Review |
| `Deny` | Denied |

Use fictional data only when demonstrating the Sandbox application.

## Production deployment

The application is deployed as a Render Python Web Service. Render automatically
deploys new commits from the GitHub `main` branch.

| Setting | Production value |
|---|---|
| Runtime | Python 3.14 |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn app:app` |
| Health-check path | `/health` |
| Credentials | Render environment variables |

Production verification included the homepage, static assets, health check,
server-validation error page, and all three Sandbox outcomes. The deployment
does not contain a database or persistent applicant-data store.

To reproduce the deployment, create a Render **Web Service** from this
repository, use the commands above, and add `ALLOY_WORKFLOW_TOKEN` and
`ALLOY_WORKFLOW_SECRET` in Render's **Environment** settings. Do not upload or
commit a local `.env` file.

Do not set `FLASK_DEBUG` in Render. `ALLOY_EVALUATIONS_URL` should also remain
unset unless the service intentionally needs a different Alloy environment.

These commands follow Render's official
[Flask deployment guide](https://render.com/docs/deploy-flask). Render recommends
storing credentials as
[environment variables](https://render.com/docs/configure-environment-variables),
and `.python-version` pins the runtime family as described in its
[Python version guide](https://render.com/docs/python-version).

## Security considerations

- Credentials are loaded from environment variables and never sent to the
  browser or written to logs.
- Applicant values and the Alloy response body are not logged.
- API requests use HTTPS, Basic Authentication, and separate connect/read
  timeouts. POST requests are not automatically retried because duplicate
  evaluations could be created.
- Server-side validation is authoritative; client-side checks improve usability
  but are not a security boundary.
- Responses use `Cache-Control: no-store` and restrictive browser security
  headers because forms contain sensitive identity information.
- Request size is limited. The application does not persist applicant data.
- This demonstration does not include user accounts, sessions, rate limiting,
  CSRF tokens, or a production privacy/consent program. Those controls should be
  assessed before adapting it beyond the take-home scope.

See [integration_notes.md](integration_notes.md) for API discovery, field mapping,
validation decisions, and lessons learned.
