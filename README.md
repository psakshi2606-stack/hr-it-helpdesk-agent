# PeopleDesk AI — Security and MVP Upgrade

This folder is an **upgrade overlay** for the existing `hr-it-helpdesk-agent` repository. It is not a claim of production certification. Copy the replacement `app/` files, `tests/test_upgrade.py`, `policies/`, and supporting files into your existing repository after backing it up.

## What's improved
- Bearer-token authentication for API routes (no silent unauthenticated API mode).
- Four roles: employee, HR agent, IT agent, administrator.
- Employee ticket ownership checks and department-scoped agent access.
- Ticket assignment, status transitions, resolution notes, timestamps and event history.
- MCP ticket retrieval by ID; global listing disabled unless explicitly enabled.
- PII/secret redaction expanded to simple password/OTP patterns.
- Policy retrieval split into sections with file and section citations.
- Input validation, consistent HTTP errors and additive SQLite schema migration.
- New tests for access control, lifecycle, validation, citations and redaction.

## Installation
Use Python 3.11+ in a virtual environment:

```bash
python -m venv .venv
# Activate the environment
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env`, generate unique high-entropy tokens, and configure `HELPDESK_TOKENS` in the process environment or your secret manager. The value is JSON mapping bearer tokens to `{ "user_id": "...", "role": "employee|hr_agent|it_agent|admin" }`. Never commit real tokens. The example tokens are placeholders and must be replaced.

Start the API:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

For a local-only demo without configured tokens, `ALLOW_INSECURE_LOCAL=true` grants local-demo admin access. Do not use this option on a shared machine, public host, or production deployment.

## API examples

```bash
curl -H 'Authorization: Bearer YOUR_TOKEN' http://127.0.0.1:8000/api/tickets
curl -X POST -H 'Authorization: Bearer YOUR_TOKEN' -H 'Content-Type: application/json' \
  -d '{"category":"IT","subject":"VPN issue","description":"VPN disconnects repeatedly","priority":"Normal"}' \
  http://127.0.0.1:8000/api/tickets
```

Endpoints:
- `GET /health` — public health check.
- `POST /api/ask` — policy Q&A; authenticated.
- `POST /api/tickets` — create ticket; authenticated.
- `GET /api/tickets` — employee's own tickets; agents see their department; admins see all.
- `GET /api/tickets/{id}` — owner, relevant department agent, or admin.
- `PATCH /api/tickets/{id}` — agents/admin update status, assignee, resolution.

## MCP
Run `python -m app.mcp_server` from the repository root. Tools include create, get-by-ID, update, and optionally list. Global list is disabled unless `HELPDESK_MCP_ALLOW_GLOBAL_LIST=true`. MCP stdio is intended for a trusted local agent session; it is not a substitute for network identity and authorization. Do not connect it to shared employee data without an authenticated MCP gateway or equivalent access controls.

## Policy documents
Replace the fictional Markdown files under `policies/` with current, approved, non-confidential company policy documents. Preserve section headings for useful citations. Do not ingest employee records or confidential case files as general policy knowledge. The retrieval engine is lexical TF-IDF, not an LLM; validate relevance against a company-specific question set and tune `POLICY_MIN_SCORE` carefully.

## Tests

```bash
pytest -q
```

The upgrade test file is designed to test the added controls. Run the full existing suite too. A passing test suite is not a security audit or proof of policy correctness.

## Important limitations before commercial / production deployment
- The token map is a lightweight starter mechanism, not a full identity provider. Use OAuth/OIDC, managed secrets and token rotation for real deployments.
- MCP stdio tools operate with the local process's authority. Global listing must remain disabled unless a trusted authorization boundary exists.
- Regex PII masking is incomplete; use tested DLP controls and minimize stored data.
- SQLite is suitable for local/single-instance demos, not a horizontally scaled multi-tenant service.
- No rate limiting, CSRF strategy, audit export, notification service, SLA scheduler, backup/restore workflow or formal retention/deletion automation is included.
- Have an independent security and privacy review before processing real employee information.
