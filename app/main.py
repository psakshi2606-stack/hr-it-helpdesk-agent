from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from app.core import answer_question,create_ticket,init_db
ROOT=Path(__file__).resolve().parents[1]
app=FastAPI(title='HR/IT Helpdesk Agent',version='1.0.0',description='Policy-grounded employee support assistant')
app.mount('/static',StaticFiles(directory=ROOT/'frontend'),name='static')
class AskRequest(BaseModel): question:str=Field(min_length=2,max_length=2000)
class TicketRequest(BaseModel):
    category:str
    subject:str=Field(min_length=3,max_length=160)
    description:str=Field(min_length=5,max_length=3000)
    priority:str='Normal'
@app.on_event('startup')
def startup():init_db()
@app.get('/')
def home():return FileResponse(ROOT/'frontend'/'index.html')
@app.post('/api/ask')
def ask(payload:AskRequest):return answer_question(payload.question)
@app.post('/api/tickets')
def ticket(payload:TicketRequest):
    tid=create_ticket(payload.category,payload.subject,payload.description,payload.priority)
    return {'ticket_id':tid,'status':'Open','message':f'Ticket #{tid} created successfully.'}
