# PeopleDesk AI — HR/IT Helpdesk Agent
🚀 **Live Demo:** https://peopledesk-ai.onrender.com

An intelligent HR & IT Helpdesk Agent featuring RAG-based policy assistance, MCP-powered ticket management, security guardrails, PII protection, and voice interaction.

**Tech Stack:** Python, FastAPI, RAG, MCP, HTML, CSS, JavaScript.

**GitHub Repository:** https://github.com/psakshi2606-stack/hr-it-helpdesk-agent

A small, runnable HR/IT support assistant built with FastAPI, policy retrieval, deterministic guardrails, a browser voice interface, SQLite ticketing, and an MCP server exposing ticket tools.

> **Demo / assessment project:** the included HR and IT policies are fictional sample documents. They are not an employer's official policies. Replace them with approved, non-confidential policy documents before any real deployment. This project is a prototype, not a production employee-data system.

## Features

- **Policy RAG:** retrieves relevant passages from Markdown policy files using TF-IDF and returns source filenames. No model is allowed to invent policy facts; if evidence is weak, the assistant abstains.
- **Scope guardrail:** only HR/IT-related topics are handled; unrelated questions receive a scope response.
- **Prompt-injection guardrail:** blocks common attempts to override instructions or reveal hidden prompts.
- **PII minimization:** redacts email addresses, phone-like values, and 12-digit ID-like values before ticket storage and before retrieval. This is a basic demo filter, not a complete DLP solution.
- **Voice UI:** browser SpeechRecognition for voice input (browser-dependent) and SpeechSynthesis for spoken replies.
- **Ticket workflow:** create HR/IT tickets with priority in SQLite.
- **MCP tools:** `create_helpdesk_ticket` and `get_recent_tickets` via stdio MCP server.
- **Docker:** Dockerfile and Compose configuration included.

## Architecture

```text
Employee (text or voice)
        |
        v
Browser UI (SpeechRecognition + SpeechSynthesis)
        |
        v
FastAPI (/api/ask, /api/tickets)
        |
        +--> Guardrails: injection check -> scope check -> PII redaction
        |
        +--> TF-IDF retrieval over policies/*.md -> evidence excerpts + source names
        |
        +--> SQLite ticket store <--- MCP stdio server (ticket tools)
```

## Run locally (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. If PowerShell blocks activation, use `cmd` and run `.venv\Scripts\activate.bat`.

## Run tests

```powershell
python -m pytest -q
```

The suite covers HR/IT policy retrieval, out-of-scope refusal, two prompt-injection cases, unanswerable questions, PII redaction, ticket creation, and invalid ticket categories. Run the command in your environment and update the results section below with the actual output from your run.

### Test results

**Verified in the packaging environment:** `12 passed in 1.07s` using `python -m pytest -q`. FastAPI smoke checks also returned `200` for `GET /`, `POST /api/ask`, and `POST /api/tickets`. Re-run after any changes and replace these results with your own output if they differ.

## Run with Docker

```bash
docker compose up --build
```

Then open <http://localhost:8000>.

## Run the MCP server

Install the dependencies, then run:

```bash
python -m app.mcp_server
```

The MCP server uses stdio and exposes:

| Tool | Purpose |
|---|---|
| `create_helpdesk_ticket` | Create an HR/IT ticket with category, subject, description, and priority |
| `get_recent_tickets` | List recent tickets (maximum 200) |

Example MCP client configuration (adjust the absolute path for your machine):

```json
{
  "mcpServers": {
    "peopledesk": {
      "command": "python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "C:/path/to/hr-it-helpdesk-agent"
    }
  }
}
```

## API

- `GET /` — web interface
- `POST /api/ask` — JSON body: `{"question":"How do I reset my password?"}`
- `POST /api/tickets` — JSON body: `{"category":"IT","subject":"VPN issue","description":"VPN disconnects","priority":"Normal"}`

Interactive API docs are at <http://127.0.0.1:8000/docs>.

## Voice interface notes

Voice input uses the browser Web Speech API and is best supported in Chromium-based browsers. Browser support and microphone permissions vary. Speech recognition may rely on browser/vendor services; do not use it for sensitive or confidential speech. Voice replies use the browser's built-in speech synthesis.

## Security and production gaps

This is an assessment-ready prototype, not a production-ready HR platform. Before real deployment, add authentication/authorization, HTTPS, role-based ticket access, audit logging, rate limiting, secure secrets management, approved identity verification, retention/deletion controls, robust PII detection, malware-safe document ingestion, monitoring, backups, and a security review. SQLite is used for easy local setup; use a managed database for multi-user production use.

## Repository checklist

- [x] Public-repo-ready source structure and README
- [x] Policy retrieval and citations by filename
- [x] Scope and prompt-injection guardrails
- [x] PII redaction before ticket storage
- [x] Browser voice input/output controls
- [x] HR/IT ticket creation
- [x] MCP server tools
- [x] Dockerfile and Compose
- [x] Automated test suite (12 tests)
- [x] Execute tests locally: 12 passed
- [ ] Push to your GitHub account and verify repository visibility
