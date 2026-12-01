from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional

from langchain_core.tools import BaseTool, StructuredTool, ToolException

from ._client import DEFAULT_BASE_URL, Call402Client, Call402Error, PaymentSigner, load_catalog


class Call402ToolException(ToolException):
    """Raised by a Call402 tool on any non-2xx answer. `.error` is the Call402Error
    (a Call402PaymentRequired on 402, with `.payment_required` to sign)."""

    def __init__(self, error: Call402Error):
        self.error = error
        detail = {k: error.body.get(k) for k in ("code", "message", "charged", "request_id", "price_usd") if k in error.body}
        if getattr(error, "payment_required", None):
            detail["payment_required"] = error.payment_required
        super().__init__(f"{error} {json.dumps(detail, default=str)}")


def _make_tool(client: Call402Client, spec: Dict[str, Any], handle_errors: bool) -> BaseTool:
    route = spec["route"]

    def _run(**kwargs: Any) -> Dict[str, Any]:
        args = {k: v for k, v in kwargs.items() if v is not None}
        try:
            return client.call(route, args)
        except Call402Error as e:
            raise Call402ToolException(e) from e

    return StructuredTool.from_function(
        func=_run,
        name=spec["name"],
        description=f"{spec['description']} [Call402 POST {route}]",
        args_schema=spec["inputSchema"],
        handle_tool_error=handle_errors,
        metadata={"call402_route": route, "call402_price_usd": spec["price_usd"]},
    )


def get_call402_tools(
    payment_signer: Optional[PaymentSigner] = None,
    *,
    include: Optional[Iterable[str]] = None,
    live_catalog: bool = False,
    base_url: str = DEFAULT_BASE_URL,
    handle_errors: bool = False,
    client: Optional[Call402Client] = None,
) -> List[BaseTool]:
    """Return LangChain tools for the Call402 tools (all 28 by default).

    payment_signer: your own x402 signer (see README). Without one, a call raises
      Call402ToolException carrying the 402 PaymentRequired; nothing is charged.
    handle_errors: False (default) raises errors to your code. True returns the error
      text, including the 402 requirements, to the agent as the tool result.
    """
    client = client or Call402Client(base_url=base_url, payment_signer=payment_signer)
    specs = load_catalog(live=live_catalog, base_url=base_url)
    if include is not None:
        wanted = set(include)
        unknown = wanted - {s["name"] for s in specs}
        if unknown:
            raise ValueError(f"Unknown Call402 tool(s): {sorted(unknown)}")
        specs = [s for s in specs if s["name"] in wanted]
    return [_make_tool(client, s, handle_errors) for s in specs]
