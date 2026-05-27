"""
MCP context injector for agent prompts.

Queries all active MCP tools from the database and formats them as available tools
for agents to reference in their responses. Injected into task runner prompts,
standalone task prompts, and agent session prompts.
"""

import logging
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def get_mcp_context(db: Session) -> str:
    """
    Returns a Markdown-formatted string listing all active MCP tools
    that agents can use for executing real operations.
    Returns "" if no active tools exist.
    """
    try:
        from app.mcp.models import MCPServer, MCPTool

        servers = (
            db.query(MCPServer)
            .filter(MCPServer.is_active == True)
            .order_by(MCPServer.name)
            .all()
        )

        if not servers:
            return ""

        lines = ["## Ferramentas MCP Disponíveis"]
        has_any = False

        for server in servers:
            tools = (
                db.query(MCPTool)
                .filter(
                    MCPTool.server_id == server.id,
                    MCPTool.is_active == True,
                )
                .order_by(MCPTool.name)
                .all()
            )
            if not tools:
                continue

            has_any = True
            lines.append(f"\n### Servidor: {server.name}")
            lines.append(f"Comando: `{server.command}`")
            for tool in tools:
                sensitivity = " (sensível)" if tool.is_sensitive else ""
                approval = " [requer aprovação]" if tool.requires_approval else ""
                desc = tool.description or "sem descrição"
                schema_hint = ""
                if tool.input_schema:
                    try:
                        props = tool.input_schema.get("properties", {})
                        if props:
                            param_names = list(props.keys())
                            schema_hint = f" — parâmetros: {', '.join(param_names[:5])}"
                    except Exception:
                        pass
                lines.append(
                    f"- **{tool.name}**{sensitivity}{approval}: {desc}{schema_hint}"
                )

        return "\n".join(lines) if has_any else ""

    except Exception as exc:
        logger.debug("get_mcp_context error: %s", exc)
        return ""
