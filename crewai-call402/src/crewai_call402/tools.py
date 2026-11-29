from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Literal, Optional, Type

from crewai.tools import BaseTool
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, create_model

from ._client import DEFAULT_BASE_URL, Call402Client, PaymentSigner, load_catalog

_SCALARS = {"string": str, "integer": int, "number": float, "boolean": bool}


def _py_type(schema: Dict[str, Any]) -> Any:
    if "enum" in schema:
        return Literal[tuple(schema["enum"])]  # type: ignore[valid-type]
    t = schema.get("type")
    if t in _SCALARS:
        return _SCALARS[t]
    if t == "array":
        return List[_py_type(schema.get("items", {}))]  # type: ignore[misc]
    if t == "object":
        return Dict[str, Any]
    return Any


def _args_model(name: str, schema: Dict[str, Any]) -> Type[BaseModel]:
    """Pydantic args model from the tool's JSON inputSchema (CrewAI needs a BaseModel)."""
    required = set(schema.get("required", []))
    fields: Dict[str, Any] = {}
    for prop, ps in schema.get("properties", {}).items():
        typ = _py_type(ps)
        desc = ps.get("description")
        if prop in required:
            fields[prop] = (typ, Field(..., description=desc))
        else:
            fields[prop] = (Optional[typ], Field(None, description=desc))
    model_name = "".join(p.capitalize() for p in name.split("_")) + "Input"
    return create_model(model_name, __config__=ConfigDict(extra="forbid"), **fields)


class Call402Tool(BaseTool):
    """One Call402 tool. Errors (402 included) are raised, not hidden."""

    route: str
    price_usd: str
    _client: Call402Client = PrivateAttr()

    def __init__(self, client: Call402Client, **data: Any):
        super().__init__(**data)
        self._client = client

    def _run(self, **kwargs: Any) -> str:
        args = {k: v for k, v in kwargs.items() if v is not None}
        return json.dumps(self._client.call(self.route, args), default=str)


def get_call402_tools(
    payment_signer: Optional[PaymentSigner] = None,
    *,
    include: Optional[Iterable[str]] = None,
    live_catalog: bool = False,
    base_url: str = DEFAULT_BASE_URL,
    client: Optional[Call402Client] = None,
) -> List[Call402Tool]:
    """Return CrewAI tools for the Call402 tools (all 17 by default).

    payment_signer: your own x402 signer (see README). Without one, a call raises
      Call402PaymentRequired carrying the 402 PaymentRequired; nothing is charged.
    """
    client = client or Call402Client(base_url=base_url, payment_signer=payment_signer)
    specs = load_catalog(live=live_catalog, base_url=base_url)
    if include is not None:
        wanted = set(include)
        unknown = wanted - {s["name"] for s in specs}
        if unknown:
            raise ValueError(f"Unknown Call402 tool(s): {sorted(unknown)}")
        specs = [s for s in specs if s["name"] in wanted]
    return [
        Call402Tool(
            client,
            name=s["name"],
            description=f"{s['description']} [Call402 POST {s['route']}]",
            args_schema=_args_model(s["name"], s["inputSchema"]),
            route=s["route"],
            price_usd=s["price_usd"],
        )
        for s in specs
    ]
