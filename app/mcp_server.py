"""Local stdio MCP ticket tools. Global listing is disabled unless explicitly enabled."""
import os
from mcp.server.fastmcp import FastMCP
from app.core import create_ticket, list_tickets, get_ticket, update_ticket
mcp = FastMCP('peopledesk-helpdesk')

@mcp.tool()
def create_helpdesk_ticket(category: str, subject: str, description: str, priority: str='Normal', requester_id: str='mcp-user') -> dict:
    """Create an HR or IT ticket. Do not include passwords, OTPs, or unnecessary sensitive data."""
    ticket_id = create_ticket(category, subject, description, priority, requester_id=requester_id)
    return {'ticket_id': ticket_id, 'status': 'Open'}

@mcp.tool()
def get_helpdesk_ticket(ticket_id: int) -> dict:
    """Retrieve one ticket by ID. Use only in a trusted, user-authorized local MCP session."""
    row = get_ticket(ticket_id)
    return row or {'error': 'Ticket not found'}

@mcp.tool()
def get_recent_tickets(limit: int=20) -> list[dict]:
    """List all tickets only when HELPDESK_MCP_ALLOW_GLOBAL_LIST=true is explicitly set."""
    if os.getenv('HELPDESK_MCP_ALLOW_GLOBAL_LIST', '').lower() != 'true':
        return [{'error': 'Global ticket listing is disabled. Enable only in a trusted, access-controlled environment.'}]
    return list_tickets(limit=limit, include_all=True)

@mcp.tool()
def update_helpdesk_ticket(ticket_id: int, actor_id: str, status: str=None, assignee_id: str=None, resolution: str=None) -> dict:
    """Update ticket status, assignment, or resolution in a trusted local MCP session."""
    try:
        result = update_ticket(ticket_id, actor_id, status=status, assignee_id=assignee_id, resolution=resolution)
        return result or {'error': 'Ticket not found'}
    except ValueError as exc:
        return {'error': str(exc)}

if __name__ == '__main__': mcp.run(transport='stdio')
