"""Restricted local MCP interface for PeopleDesk ticket creation.

Ticket retrieval, updates, and global listing must use the authenticated
FastAPI API, which enforces user identity and role-based authorization.
"""
from mcp.server.fastmcp import FastMCP
from app.core import create_ticket

mcp = FastMCP("peopledesk-helpdesk")


@mcp.tool()
def create_helpdesk_ticket(
    category: str,
    subject: str,
    description: str,
    priority: str = "Normal",
) -> dict:
    """Create an HR or IT ticket under the MCP integration identity.

    This tool does not authenticate individual employees. Do not submit
    passwords, OTPs, recovery codes, or unnecessary sensitive information.
    """
    try:
        ticket_id = create_ticket(
            category,
            subject,
            description,
            priority,
            requester_id="mcp-service",
        )
        return {
            "ticket_id": ticket_id,
            "status": "Open",
            "requester_id": "mcp-service",
        }
    except ValueError as exc:
        return {"error": str(exc)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
