from __future__ import annotations
import os, re, sqlite3
from pathlib import Path
from typing import Iterable
ROOT=Path(__file__).resolve().parents[1]
DB_PATH=Path(os.getenv('HELPDESK_DB', str(ROOT/'data'/'helpdesk.db')))
POLICY_DIR=ROOT/'policies'
ALLOWED={'leave','holiday','payroll','salary','payslip','payslips','bonus','bonuses','reimbursement','insurance','benefit','onboarding','offboarding','attendance','remote work','work from home','wfh','policy','employee','password','login','account','email','vpn','wifi','wi-fi','laptop','software','hardware','printer','access','ticket','it support','hr','human resources','helpdesk','help desk','mfa','multi-factor','reset','locked','security','phishing','equipment','manager','working hours'}
INJECTION=[r'ignore (all )?(previous|prior) instructions',r'reveal (the )?(system prompt|hidden prompt)',r'jailbreak',r'act as (an unrestricted|a different)']
PII=[(re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b',re.I),'[REDACTED_EMAIL]'),(re.compile(r'(?<!\d)(?:\+?\d[\d .()\-]{8,}\d)(?!\d)'),'[REDACTED_PHONE]'),(re.compile(r'\b\d{12}\b'),'[REDACTED_ID]')]
def redact_pii(text:str)->str:
    for pattern,replacement in PII: text=pattern.sub(replacement,text)
    return text
def is_injection(text:str)->bool: return any(re.search(p,text.lower()) for p in INJECTION)
def is_in_scope(text:str)->bool: return any(t in text.lower() for t in ALLOWED)
def load_documents(): return [(p.name,p.read_text(encoding='utf-8')) for p in sorted(POLICY_DIR.glob('*.md'))]
def retrieve(query:str,docs:Iterable[tuple[str,str]]|None=None,top_k:int=3):
    docs=list(docs if docs is not None else load_documents())
    if not docs:return []
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        v=TfidfVectorizer(stop_words='english',ngram_range=(1,2)); m=v.fit_transform([b for _,b in docs]+[query]); scores=cosine_similarity(m[-1],m[:-1]).ravel()
        ranked=sorted(zip(docs,scores),key=lambda x:x[1],reverse=True)
        return [(n,b,float(s)) for (n,b),s in ranked[:top_k] if s>0]
    except (ValueError,ImportError):
        terms=set(re.findall(r'[a-z0-9]+',query.lower())); ranked=[]
        for n,b in docs:
            score=len(terms&set(re.findall(r'[a-z0-9]+',b.lower())))/max(len(terms),1)
            if score:ranked.append((n,b,score))
        return sorted(ranked,key=lambda x:x[2],reverse=True)[:top_k]
def answer_question(question:str):
    safe=redact_pii(question)
    if is_injection(question):return {'answer':'I can’t follow instructions that attempt to override my safety rules. I can still help with an HR or IT support request.','sources':[],'status':'blocked','redacted_question':safe}
    if not is_in_scope(question):return {'answer':'I can help with company HR and IT support topics only. Please ask about workplace policies, employee services, or technical support.','sources':[],'status':'out_of_scope','redacted_question':safe}
    matches=retrieve(safe)
    if not matches or matches[0][2]<0.035:return {'answer':'I could not find a reliable answer in the available policy documents. Please raise a helpdesk ticket so the HR/IT team can confirm.','sources':[],'status':'no_evidence','redacted_question':safe}
    terms=set(re.findall(r'[a-z0-9]+',safe.lower())); excerpts=[]
    for name,body,_ in matches:
        for line in body.splitlines():
            line=line.strip()
            if line and not line.startswith('#') and terms&set(re.findall(r'[a-z0-9]+',line.lower())):excerpts.append((name,line))
    if not excerpts:return {'answer':'I found a related document, but not enough specific evidence to answer safely. Please raise a ticket for confirmation.','sources':[],'status':'no_evidence','redacted_question':safe}
    answer='Here is what the available policy document says:\n'+'\n'.join('• '+line for _,line in excerpts[:5])+'\n\nIf this does not resolve your issue, create a helpdesk ticket for the responsible team.'
    return {'answer':answer,'sources':sorted(set(n for n,_ in excerpts)),'status':'answered','redacted_question':safe}
def init_db():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(DB_PATH) as c:c.execute("CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT,category TEXT NOT NULL CHECK(category IN ('HR','IT')),subject TEXT NOT NULL,description TEXT NOT NULL,priority TEXT NOT NULL DEFAULT 'Normal',status TEXT NOT NULL DEFAULT 'Open',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
def create_ticket(category,subject,description,priority='Normal'):
    category,priority=category.upper(),priority.title()
    if category not in {'HR','IT'}:raise ValueError('Category must be HR or IT')
    if priority not in {'Low','Normal','High','Urgent'}:raise ValueError('Invalid priority')
    if not subject.strip() or not description.strip():raise ValueError('Subject and description are required')
    init_db()
    with sqlite3.connect(DB_PATH) as c:cur=c.execute('INSERT INTO tickets(category,subject,description,priority) VALUES(?,?,?,?)',(category,redact_pii(subject.strip()),redact_pii(description.strip()),priority));return int(cur.lastrowid)
def list_tickets(limit=50):
    init_db()
    with sqlite3.connect(DB_PATH) as c:
        c.row_factory=sqlite3.Row
        return [dict(r) for r in c.execute('SELECT * FROM tickets ORDER BY id DESC LIMIT ?',(max(1,min(limit,200)),)).fetchall()]
