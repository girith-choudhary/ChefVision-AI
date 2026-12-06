"""Decorator used to mark service endpoints for the assistant tool registry."""


AI_TOOL_ATTR = "__ai_tool__"


def ai_tool(description: str, *, name: str | None = None):
    """Attach assistant-tool metadata to an endpoint function."""
    def decorate(endpoint):
        if getattr(endpoint, AI_TOOL_ATTR, None):
            raise RuntimeError(f"Endpoint is already exposed as an AI tool: {endpoint.__name__}")

        setattr(endpoint, AI_TOOL_ATTR, {"name": name, "description": description})
        return endpoint

    return decorate
