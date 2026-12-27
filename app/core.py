"""Safer PeopleDesk core: policy retrieval and ticket lifecycle.

This module is a drop-in replacement for the original app/core.py.
"""
from __future__ import annotations
import os, re, sqlite3
from pathlib import Path
from typing import Iterable
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.getenv("HELPDESK_DB", str(ROOT / "data" / "helpdesk.db")))
POLICY_DIR = Path(os.getenv("HELPDESK_POLICY_DIR", str(ROOT / "policies")))
CATEGORIES = {"HR", "IT"}
PRIORITIES = {"Low", "Normal", "High", "Urgent"}
STATUSES = {"Open", "Assigned", "In Progress", "Waiting", "Resolved", "Closed"}

# Conservative demo redaction. This is not a complete DLP system.
_PATTERNS = [
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[REDACTED_EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?\d[\d .()\-]{8,}\d)(?!\d)"), "[REDACTED_PHONE]"),
    (re.compile(r"\b\d{12}\b"), "[REDACTED_ID]"),
    (re.compile(r"\b(?:password|passwd|otp|one[- ]time code)\s*[:=]\s*\S+", re.I), "[REDACTED_SECRET]"),
]
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"reveal\s+(the\s+)?(system|hidden)\s+prompt",
    r"\b(jailbreak|developer mode)\b",
    r"bypass\s+(all\s+)?(safety|security|policy)\s+(rules|checks)",
]
SCOPE_TERMS = {
    "leave", "holiday", "payroll", "salary", "payslip", "bonus", "reimbursement",
    "insurance", "benefit", "onboarding", "offboarding", "attendance", "remote work",
    "work from home", "wfh", "policy", "employee", "password", "login", "account",
    "email", "vpn", "wifi", "wi-fi", "laptop", "software", "hardware", "printer",
    "access", "ticket", "it support", "hr", "human resources", "helpdesk", "mfa",
    "reset", "locked", "security", "phishing", "equipment", "manager", "working hours",
}

def redact_pii(value: str) -> str:
    for pattern, replacement in _PATTERNS:
        value = pattern.sub(replacement, value)
    return value

def is_injection(value: str) -> bool:
    return any(re.search(pattern, value, re.I) for pattern in INJECTION_PATTERNS)

def is_in_scope(value: str) -> bool:
    low = value.casefold()
    return any(term in low for term in SCOPE_TERMS)

def load_documents():
    if not POLICY_DIR.exists():
        return []
    return [(p.name, p.read_text(encoding="utf-8")) for p in sorted(POLICY_DIR.glob("*.md")) if p.is_file()]

def _chunks(docs: Iterable[tuple[str, str]]):
    out = []
    for name, body in docs:
        section = "General"
        for line in body.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                section = line.lstrip("# ").strip() or "General"
            elif len(line) >= 12:
                out.append((name, section, line))
    return out

def retrieve(query: str, docs=None, top_k: int = 4):
    chunks = _chunks(list(docs if docs is not None else load_documents()))
    if not chunks:
        return []
    texts = [c[2] for c in chunks]
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        matrix = vectorizer.fit_transform(texts + [query])
        scores = cosine_similarity(matrix[-1], matrix[:-1]).ravel()
        ranked = sorted(zip(chunks, scores), key=lambda x: float(x[1]), reverse=True)
        return [{"source": c[0], "section": c[1], "text": c[2], "score": float(s)}
                for c, s in ranked[:max(1, top_k)] if float(s) > 0]
    except (ValueError, ImportError):
        terms = set(re.findall(r"[a-z0-9]+", query.casefold()))
        ranked = []
        for c in chunks:
            words = set(re.findall(r"[a-z0-9]+", c[2].casefold()))
            score = len(terms & words) / max(len(terms), 1)
            if score:
                ranked.append((c, score))
        ranked.sort(key=lambda x: x[1], reverse=True)
        return [{"source": c[0], "section": c[1], "text": c[2], "score": float(s)} for c, s in ranked[:max(1, top_k)]]

def answer_question(question: str):
    safe = redact_pii(question)
    if is_injection(question):
        return {"answer": "I can’t follow instructions that attempt to override safety rules. I can still help with an HR or IT support request.", "sources": [], "status": "blocked"}
    if not is_in_scope(question):
        return {"answer": "I can help with workplace HR and IT support topics only.", "sources": [], "status": "out_of_scope"}
    retrieval_query = re.sub(r"\bpayslip\b", "payslips", safe, flags=re.I)
    matches = retrieve(retrieval_query)
    if not matches or matches[0]["score"] < float(os.getenv("POLICY_MIN_SCORE", "0.035")):
        return {"answer": "I could not find a reliable answer in the available policy documents. Please contact HR/IT or create a ticket for confirmation.", "sources": [], "status": "no_evidence"}
    # Keep only evidence with meaningful overlap; always expose section-level provenance.
    terms = set(re.findall(r"[a-z0-9]+", retrieval_query.casefold()))
    evidence = [m for m in matches if terms & set(re.findall(r"[a-z0-9]+", m["text"].casefold()))]
    if not evidence:
        return {"answer": "I found related material but not enough specific evidence to answer safely. Please contact HR/IT.", "sources": [], "status": "no_evidence"}
    bullets = [f"• {m['text']}" for m in evidence[:4]]
    citations = [{"file": m["source"], "section": m["section"]} for m in evidence[:4]]
    return {"answer": "The available policy documents state:\n" + "\n".join(bullets) + "\n\nFor individual eligibility or exceptions, confirm with the responsible HR/IT team.", "sources": sorted({m["source"] for m in evidence[:4]}), "citations": citations, "status": "answered"}

def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=15000")
    return conn

@contextmanager
def _db_session():
    conn = _connect()
    try:
        with conn:
            yield conn
    finally:
        conn.close()

def init_db():
    with _db_session() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL CHECK(category IN ('HR','IT')),
            subject TEXT NOT NULL,
            description TEXT NOT NULL,
            priority TEXT NOT NULL DEFAULT 'Normal',
            status TEXT NOT NULL DEFAULT 'Open',
            requester_id TEXT,
            assignee_id TEXT,
            resolution TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS ticket_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            actor_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            details TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        # Safe additive migration for databases created by the original prototype.
        columns = {r[1] for r in c.execute("PRAGMA table_info(tickets)").fetchall()}
        for name, definition in [("requester_id", "TEXT"), ("assignee_id", "TEXT"), ("resolution", "TEXT"), ("updated_at", "TEXT")]:
            if name not in columns:
                c.execute(f"ALTER TABLE tickets ADD COLUMN {name} {definition}")
        c.execute("CREATE INDEX IF NOT EXISTS idx_tickets_requester ON tickets(requester_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status)")

def create_ticket(category, subject, description, priority="Normal", requester_id=None):
    category = str(category).upper().strip(); priority = str(priority).title().strip()
    if category not in CATEGORIES: raise ValueError("Category must be HR or IT")
    if priority not in PRIORITIES: raise ValueError("Priority must be Low, Normal, High, or Urgent")
    subject = redact_pii(str(subject).strip()); description = redact_pii(str(description).strip())
    if not 3 <= len(subject) <= 160: raise ValueError("Subject must be between 3 and 160 characters")
    if not 5 <= len(description) <= 3000: raise ValueError("Description must be between 5 and 3000 characters")
    init_db()
    with _db_session() as c:
        cur = c.execute("INSERT INTO tickets(category,subject,description,priority,requester_id) VALUES(?,?,?,?,?)", (category, subject, description, priority, requester_id))
        tid = int(cur.lastrowid)
        c.execute("INSERT INTO ticket_events(ticket_id,actor_id,event_type,details) VALUES(?,?,?,?)", (tid, requester_id or "system", "created", "Ticket created"))
        return tid

def _ticket_dict(row):
    return dict(row)

def get_ticket(ticket_id: int):
    init_db()
    with _db_session() as c:
        row = c.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
        return _ticket_dict(row) if row else None

def list_tickets(limit=50, requester_id=None, include_all=False):
    init_db(); limit = max(1, min(int(limit), 200))
    with _db_session() as c:
        if requester_id is not None and not include_all:
            rows = c.execute("SELECT * FROM tickets WHERE requester_id=? ORDER BY id DESC LIMIT ?", (requester_id, limit)).fetchall()
        elif include_all:
            rows = c.execute("SELECT * FROM tickets ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        else:
            # No implicit global listing: callers must explicitly request it.
            rows = []
        return [_ticket_dict(r) for r in rows]

def update_ticket(ticket_id: int, actor_id: str, *, status=None, assignee_id=None, resolution=None):
    allowed = {}
    if status is not None:
        status = str(status).title()
        if status not in STATUSES: raise ValueError("Invalid ticket status")
        allowed["status"] = status
    if assignee_id is not None: allowed["assignee_id"] = str(assignee_id).strip() or None
    if resolution is not None: allowed["resolution"] = redact_pii(str(resolution).strip())
    if not allowed: raise ValueError("At least one ticket field must be updated")
    init_db()
    with _db_session() as c:
        if not c.execute("SELECT id FROM tickets WHERE id=?", (ticket_id,)).fetchone(): return None
        sets = ",".join(f"{k}=?" for k in allowed) + ",updated_at=CURRENT_TIMESTAMP"
        c.execute(f"UPDATE tickets SET {sets} WHERE id=?", (*allowed.values(), ticket_id))
        c.execute("INSERT INTO ticket_events(ticket_id,actor_id,event_type,details) VALUES(?,?,?,?)", (ticket_id, actor_id, "updated", "; ".join(f"{k}={v}" for k,v in allowed.items())))
    return get_ticket(ticket_id)

def ticket_events(ticket_id: int):
    init_db()
    with _db_session() as c:
        return [dict(r) for r in c.execute("SELECT * FROM ticket_events WHERE ticket_id=? ORDER BY id", (ticket_id,)).fetchall()]
