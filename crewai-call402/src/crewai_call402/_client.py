"""Thin Call402 REST client shared by the LangChain and CrewAI wrappers.

No new logic: it POSTs to the existing Call402 routes and follows the existing
x402 v2 flow (unpaid POST -> 402 + PAYMENT-REQUIRED -> retry with PAYMENT-SIGNATURE).
It never holds a wallet or keys. Paying is done by a signer the caller supplies.
"""
from __future__ import annotations

import base64
import json
from importlib import resources
from typing import Any, Callable, Dict, List, Optional

import httpx

DEFAULT_BASE_URL = "https://api.call402.dev"
USER_AGENT = "call402-python-wrapper/0.1.0"

# A signer receives the decoded x402 v2 PaymentRequired object from a 402 response
# and returns the value for the PAYMENT-SIGNATURE header (base64 JSON PaymentPayload),
# signed with the caller's own wallet. Return None to decline paying.
PaymentSigner = Callable[[Dict[str, Any]], Optional[str]]


def _b64json(value: Optional[str]) -> Optional[Dict[str, Any]]:
    if not value:
        return None
    try:
        return json.loads(base64.b64decode(value + "=" * (-len(value) % 4)).decode("utf-8"))
    except Exception:
        return None


class Call402Error(Exception):
    """Any non-2xx answer from Call402. Nothing is hidden: status, code, body, charged."""

    def __init__(self, status: int, body: Any, request_id: Optional[str] = None):
        self.status = status
        self.body = body if isinstance(body, dict) else {"raw": body}
        self.code = self.body.get("code")
        self.charged = self.body.get("charged")
        self.request_id = request_id or self.body.get("request_id")
        msg = self.body.get("message") or self.body.get("error") or str(body)
        super().__init__(f"Call402 HTTP {status} {self.code or ''}: {msg} (charged={self.charged}, request_id={self.request_id})")


class Call402PaymentRequired(Call402Error):
    """HTTP 402. `payment_required` is the x402 v2 PaymentRequired object to sign and retry with."""

    def __init__(self, status: int, body: Any, payment_required: Optional[Dict[str, Any]], request_id: Optional[str] = None):
        super().__init__(status, body, request_id)
        self.payment_required = payment_required
        self.price_usd = self.body.get("price_usd")


def load_catalog(live: bool = False, base_url: str = DEFAULT_BASE_URL, timeout: float = 30.0) -> List[Dict[str, Any]]:
    """The 32 Call402 tools: name, title, description, inputSchema, route, price_usd.

    live=False uses the snapshot bundled with the package (no network).
    live=True reads GET /v1/tools and GET /v1/pricing from the API now.
    """
    if not live:
        pkg = __package__ or __name__.rpartition(".")[0]
        data = json.loads(resources.files(pkg).joinpath("catalog.json").read_text("utf-8"))
        return data["tools"]
    headers = {"user-agent": USER_AGENT, "accept": "application/json"}
    with httpx.Client(base_url=base_url, timeout=timeout, headers=headers) as c:
        tools = c.get("/v1/tools").raise_for_status().json()["tools"]
        pricing = {p["tool"]: p for p in c.get("/v1/pricing").raise_for_status().json()["tools"]}
    out = []
    for t in tools:
        p = pricing.get(t["name"])
        if not p:
            continue
        out.append({
            "name": t["name"], "title": t.get("title", t["name"]), "description": t.get("description", ""),
            "inputSchema": t.get("inputSchema", {"type": "object", "properties": {}}),
            "route": p["route"], "price_usd": p["price_usd"],
        })
    return out


class Call402Client:
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        payment_signer: Optional[PaymentSigner] = None,
        timeout: float = 120.0,
        http_client: Optional[httpx.Client] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.payment_signer = payment_signer
        self._http = http_client or httpx.Client(timeout=timeout, headers={"user-agent": USER_AGENT})

    def call(self, route: str, args: Dict[str, Any], payment_signature: Optional[str] = None) -> Dict[str, Any]:
        """POST the tool. Returns the JSON body on 2xx (plus `payment_response` when settled).

        Raises Call402PaymentRequired on 402 when no signer is set (or the signer returns
        None, or a signed retry is still refused), and Call402Error on any other non-2xx.
        """
        url = f"{self.base_url}{route}"
        resp = self._post(url, args, payment_signature)
        if resp.status_code == 402 and payment_signature is None and self.payment_signer is not None:
            pr = self._payment_required(resp)
            sig = self.payment_signer(pr) if pr else None
            if sig:
                resp = self._post(url, args, sig)
        return self._finish(resp)

    def _post(self, url: str, args: Dict[str, Any], sig: Optional[str]) -> httpx.Response:
        headers = {"content-type": "application/json", "accept": "application/json"}
        if sig:
            headers["payment-signature"] = sig
        return self._http.post(url, json=args, headers=headers)

    @staticmethod
    def _body(resp: httpx.Response) -> Any:
        try:
            return resp.json()
        except Exception:
            return resp.text

    def _payment_required(self, resp: httpx.Response) -> Optional[Dict[str, Any]]:
        pr = _b64json(resp.headers.get("payment-required"))
        if pr is None:
            b = self._body(resp)
            if isinstance(b, dict) and "accepts" in b:
                pr = {k: b[k] for k in ("x402Version", "error", "resource", "accepts", "extensions") if k in b}
        return pr

    def _finish(self, resp: httpx.Response) -> Dict[str, Any]:
        rid = resp.headers.get("x-request-id")
        body = self._body(resp)
        if resp.status_code == 402:
            raise Call402PaymentRequired(402, body, self._payment_required(resp), rid)
        if resp.status_code >= 300:
            raise Call402Error(resp.status_code, body, rid)
        out = body if isinstance(body, dict) else {"result": body}
        pres = _b64json(resp.headers.get("payment-response") or resp.headers.get("x-payment-response"))
        if pres is not None:
            out = {**out, "payment_response": pres}
        return out
