# Security policy

This project is a prototype. Do not submit real employee records, credentials, bank information, medical details, or confidential HR case files to the demo.

The MCP server exposes ticket creation only and uses the fixed `mcp-service` integration identity. It does not authenticate individual employees or provide ticket retrieval and updates. Use the authenticated FastAPI API for ticket access and management.

Report suspected vulnerabilities privately to the repository owner. Include the affected version, impact, and reproducible steps without exposing real personal data. Do not publish exploit details before a fix is available.

Before production use, deploy behind HTTPS and a managed identity provider; enforce least privilege; rotate secrets; enable audit and monitoring; configure backups and retention; and obtain an independent security review.
