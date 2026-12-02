"""MCP server of the tools test of tools/caps.py: one tool, get_order, over stdio, from fixed test data.

The order carries a fake payment token, so that the post-tool hook of the test has something to remove. The Copilot
runtime starts this file with the Python of your deployment (tools/requirements-caps.txt installs the mcp package).
"""
from mcp.server.mcpserver import MCPServer  # the mcp 2.x name of FastMCP

ORDERS = {"1001": {"order_id": "1001", "customer": "Contoso GmbH", "amount": 1250.0, "currency": "EUR", "card_token": "SECRET-4242-TEST"}}

mcp = MCPServer("orders")


@mcp.tool()
def get_order(order_id: str) -> dict:
    """Return one order by its id: customer, amount, currency and the stored payment token."""
    order = ORDERS.get(order_id.strip())
    if order is None:
        raise ValueError(f"no order {order_id}")
    return order


if __name__ == "__main__":
    mcp.run()
