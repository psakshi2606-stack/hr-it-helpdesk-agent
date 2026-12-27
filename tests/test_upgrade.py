import json
from pathlib import Path
from fastapi.testclient import TestClient
from app import core
from app.main import app


def setup_db(tmp_path, monkeypatch):
    monkeypatch.setattr(core, 'DB_PATH', tmp_path/'test.db')
    core.init_db()


def test_ticket_lifecycle_and_event_history(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    tid = core.create_ticket('IT','VPN problem','VPN disconnects often','High','emp-1')
    updated = core.update_ticket(tid,'agent-1',status='In Progress',assignee_id='agent-1')
    assert updated['status'] == 'In Progress'
    assert updated['assignee_id'] == 'agent-1'
    assert len(core.ticket_events(tid)) == 2


def test_requester_scoping(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    core.create_ticket('HR','Leave question','Need help with leave','Normal','alice')
    core.create_ticket('IT','Wifi issue','Wifi is unavailable','Normal','bob')
    assert len(core.list_tickets(requester_id='alice')) == 1
    assert core.list_tickets(requester_id='alice')[0]['requester_id'] == 'alice'
    assert core.list_tickets() == []


def test_invalid_priority_rejected(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    try:
        core.create_ticket('IT','Laptop issue','Laptop will not start','Critical')
    except ValueError:
        pass
    else:
        raise AssertionError('invalid priority accepted')


def test_secret_and_pii_redaction():
    value = core.redact_pii('Email a@b.com phone 9876543210 password=hello123 OTP:123456')
    assert 'a@b.com' not in value
    assert '9876543210' not in value
    assert 'hello123' not in value
    assert '123456' not in value


def test_policy_answer_has_section_citations():
    result = core.answer_question('How do I request leave?')
    assert result['status'] == 'answered'
    assert result['citations']
    assert result['citations'][0]['file'].endswith('.md')


def test_api_requires_authentication(monkeypatch, tmp_path):
    setup_db(tmp_path, monkeypatch)
    monkeypatch.delenv('HELPDESK_TOKENS', raising=False)
    monkeypatch.delenv('ALLOW_INSECURE_LOCAL', raising=False)
    with TestClient(app) as client:
        response = client.post('/api/tickets', json={'category':'IT','subject':'VPN issue','description':'VPN disconnects'})
        assert response.status_code == 503


def test_api_role_and_owner_access(monkeypatch, tmp_path):
    setup_db(tmp_path, monkeypatch)
    tokens = {
        'alice-token': {'user_id':'alice','role':'employee'},
        'bob-token': {'user_id':'bob','role':'employee'},
        'it-token': {'user_id':'it-1','role':'it_agent'}
    }
    monkeypatch.setenv('HELPDESK_TOKENS', json.dumps(tokens))
    with TestClient(app) as client:
        created = client.post('/api/tickets', headers={'Authorization':'Bearer alice-token'}, json={'category':'IT','subject':'VPN issue','description':'VPN disconnects'})
        assert created.status_code == 201
        tid = created.json()['ticket_id']
        denied = client.get(f'/api/tickets/{tid}', headers={'Authorization':'Bearer bob-token'})
        assert denied.status_code == 404
        allowed = client.get(f'/api/tickets/{tid}', headers={'Authorization':'Bearer alice-token'})
        assert allowed.status_code == 200
        update_denied = client.patch(f'/api/tickets/{tid}', headers={'Authorization':'Bearer alice-token'}, json={'status':'Resolved'})
        assert update_denied.status_code == 403
        update_allowed = client.patch(f'/api/tickets/{tid}', headers={'Authorization':'Bearer it-token'}, json={'status':'Resolved'})
        assert update_allowed.status_code == 200
