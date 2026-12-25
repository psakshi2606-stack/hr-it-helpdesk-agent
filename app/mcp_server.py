"""MCP ticket tools. Run: python -m app.mcp_server"""
from mcp.server.fastmcp import FastMCP
from app.core import create_ticket,list_tickets
mcp=FastMCP('hr-it-helpdesk-database')
@mcp.tool()
def create_helpdesk_ticket(category:str,subject:str,description:str,priority:str='Normal')->dict:
    """Create an HR or IT support ticket."""
    return {'ticket_id':create_ticket(category,subject,description,priority),'status':'Open'}
@mcp.tool()
def get_recent_tickets(limit:int=20)->list[dict]:
    """List recent tickets; limit is capped at 200."""
    return list_tickets(limit)
if __name__=='__main__':mcp.run(transport='stdio')
