# Setup reference

Install Python 3.11+, create a virtual environment, and install `requirements.txt`.

Configure `HELPDESK_TOKENS` with unique bearer tokens and appropriate user roles. Never commit real credentials.

Start the FastAPI application:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the MCP server separately:

```bash
python -m app.mcp_server
```

The MCP server exposes only `create_helpdesk_ticket`, which creates tickets under the fixed `mcp-service` integration identity. It does not authenticate individual employees or provide ticket retrieval, updates, or global listing. Use the authenticated FastAPI API for ticket management.

See the repository README for environment variables, API usage, security limitations, and deployment guidance.
