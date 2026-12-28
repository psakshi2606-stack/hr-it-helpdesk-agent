"""FastAPI entrypoint with opt-in token authentication and role checks."""
from __future__ import annotations
import json, os, secrets
from pathlib import Path
from typing import Literal, Optional
from fastapi import FastAPI, Header, HTTPException, Depends, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from app.core import answer_question, create_ticket, get_ticket, init_db, list_tickets, update_ticket, ticket_events

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="PeopleDesk AI", version="1.1.0", description="Policy-grounded HR/IT helpdesk prototype")
if (ROOT/'frontend').is_dir():
    app.mount('/static', StaticFiles(directory=ROOT/'frontend'), name='static')

class Principal(BaseModel):
    user_id: str
    role: Literal['employee', 'hr_agent', 'it_agent', 'admin']


def _token_map():
    raw = os.getenv('HELPDESK_TOKENS', '{}')
    try:
        data = json.loads(raw)
        if not isinstance(data, dict): return {}
        # Format: {"secret-token": {"user_id":"alice","role":"employee"}}
        return {str(k): Principal.model_validate(v) for k, v in data.items()}
    except Exception:
        return {}

async def current_user(authorization: Optional[str] = Header(default=None)) -> Principal:
    tokens = _token_map()
    if not tokens:
        # No silent unauthenticated mode. Explicit local-only escape hatch for demos.
        if os.getenv('ALLOW_INSECURE_LOCAL', '').lower() == 'true':
            return Principal(user_id='local-demo', role='admin')
        raise HTTPException(status_code=503, detail='Authentication is not configured. Set HELPDESK_TOKENS before using API endpoints.')
    scheme, _, token = (authorization or '').partition(' ')
    if scheme.lower() != 'bearer' or not token:
        raise HTTPException(status_code=401, detail='Bearer token required')
    principal = next((v for k,v in tokens.items() if secrets.compare_digest(k, token)), None)
    if principal is None:
        raise HTTPException(status_code=401, detail='Invalid credentials')
    return principal

def require_roles(*roles):
    async def dependency(user: Principal = Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(status_code=403, detail='Insufficient permissions')
        return user
    return dependency

class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
class TicketRequest(BaseModel):
    category: Literal['HR','IT']
    subject: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=5, max_length=3000)
    priority: Literal['Low','Normal','High','Urgent'] = 'Normal'
class TicketUpdate(BaseModel):
    status: Optional[Literal['Open','Assigned','In Progress','Waiting','Resolved','Closed']] = None
    assignee_id: Optional[str] = Field(default=None, max_length=120)
    resolution: Optional[str] = Field(default=None, max_length=3000)

@app.on_event('startup')
def startup(): init_db()

@app.get('/health')
def health(): return {'status':'ok','service':'peopledesk-ai'}

@app.get('/')
def home():
    index = ROOT/'frontend'/'index.html'
    if index.is_file(): return FileResponse(index)
    return {'service':'PeopleDesk AI','message':'Frontend files remain in your original repository overlay.'}

@app.post('/api/ask')
def ask(payload: AskRequest, user: Principal = Depends(current_user)):
    return answer_question(payload.question)

@app.post('/api/tickets', status_code=status.HTTP_201_CREATED)
def ticket(payload: TicketRequest, user: Principal = Depends(current_user)):
    try:
        tid = create_ticket(payload.category, payload.subject, payload.description, payload.priority, requester_id=user.user_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {'ticket_id':tid,'status':'Open','message':f'Ticket #{tid} created successfully.'}

@app.get('/api/tickets')
def my_tickets(user: Principal = Depends(current_user)):
    if user.role in {'hr_agent','it_agent','admin'}:
        # Agent sees only tickets in their department; admin sees all.
        rows = list_tickets(limit=200, include_all=True)
        if user.role == 'hr_agent': rows = [r for r in rows if r['category']=='HR']
        if user.role == 'it_agent': rows = [r for r in rows if r['category']=='IT']
        return rows
    return list_tickets(limit=100, requester_id=user.user_id)

@app.get('/api/tickets/{ticket_id}')
def ticket_detail(ticket_id: int, user: Principal = Depends(current_user)):
    row = get_ticket(ticket_id)
    if not row: raise HTTPException(status_code=404, detail='Ticket not found')
    allowed = user.role == 'admin' or row['requester_id'] == user.user_id or (user.role == 'hr_agent' and row['category']=='HR') or (user.role == 'it_agent' and row['category']=='IT')
    if not allowed: raise HTTPException(status_code=404, detail='Ticket not found')
    return {'ticket':row,'events':ticket_events(ticket_id)}

@app.patch('/api/tickets/{ticket_id}')
def patch_ticket(ticket_id: int, payload: TicketUpdate, user: Principal = Depends(require_roles('hr_agent','it_agent','admin'))):
    existing = get_ticket(ticket_id)
    if not existing: raise HTTPException(status_code=404, detail='Ticket not found')
    if user.role == 'hr_agent' and existing['category'] != 'HR': raise HTTPException(status_code=404, detail='Ticket not found')
    if user.role == 'it_agent' and existing['category'] != 'IT': raise HTTPException(status_code=404, detail='Ticket not found')
    try:
        updated = update_ticket(ticket_id, user.user_id, **payload.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return updated
