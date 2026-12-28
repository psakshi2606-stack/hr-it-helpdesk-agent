# Privacy and data handling

The application stores helpdesk ticket content in SQLite. Ticket subject and description pass through basic regex-based redaction before persistence. This does not reliably detect all personal or sensitive information. Do not enter passwords, OTPs, bank details, health information, government identifiers or confidential employee case details.

Operators are responsible for defining lawful purpose, notice, access controls, retention periods, deletion procedures, backups, processor arrangements and applicable legal compliance. This repository does not provide legal advice or certify compliance with any privacy law.
