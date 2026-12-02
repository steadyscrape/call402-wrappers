import base64
import json
import os

import httpx
import pytest

from langchain_call402 import Call402Client, Call402Error, Call402PaymentRequired, load_catalog
from langchain_call402 import get_call402_tools

EXPECTED = {
    "company_jobs": ("/v1/jobs", "0.010000"),
    "company_profile": ("/v1/company-profile", "0.010000"),
    "hiring_summary": ("/v1/hiring-summary", "0.020000"),
    "uk_company": ("/v1/uk-company", "0.010000"),
    "keyword_suggestions": ("/v1/keyword-suggestions", "0.010000"),
    "seo_audit": ("/v1/seo-audit", "0.010000"),
    "domain_expiry": ("/v1/domain-expiry", "0.010000"),
    "form_d_filings": ("/v1/form-d-filings", "0.020000"),
    "job_search": ("/v1/job-search", "0.020000"),
    "pdf_to_markdown": ("/v1/pdf-to-markdown", "0.010000"),
    "patent_search": ("/v1/patents", "0.010000"),
    "website_screenshot": ("/v1/screenshot", "0.010000"),
    "product_price": ("/v1/product-price", "0.010000"),
    "agent_readiness": ("/v1/agent-readiness", "0.005000"),
    "geo_page_changes": ("/v1/geo-page-changes", "0.040000"),
    "str_profit_calculator": ("/v1/str-profit-calculator", "0.010000"),
    "guest_message_script": ("/v1/guest-message-script", "0.010000"),
    "content_calendar": ("/v1/content-calendar", "0.020000"),
    "welcome_book": ("/v1/welcome-book", "0.010000"),
    "prediction_markets": ("/v1/prediction-markets", "0.010000"),
    "remote_jobs": ("/v1/remote-jobs", "0.030000"),
    "tiktok_top_ads": ("/v1/tiktok-top-ads", "0.020000"),
    "building_permits": ("/v1/building-permits", "0.010000"),
    "public_tenders": ("/v1/public-tenders", "0.010000"),
    "pdf_ocr": ("/v1/pdf-ocr", "0.020000"),
    "bulk_file_download": ("/v1/bulk-file-download", "0.020000"),
    "apify_store_tracker": ("/v1/apify-store", "0.005000"),
    "wcag_quick_check": ("/v1/wcag-quick-check", "0.010000"),
    "website_clean_text": ("/v1/website-clean-text", "0.005000"),
    "x402_check": ("/v1/x402-check", "0.005000"),
    "citation_check": ("/v1/citation-check", "0.010000"),
    "cloud_price_compare": ("/v1/cloud-price-compare", "0.030000"),
}

PR = {
    "x402Version": 2, "error": "Payment required",
    "resource": {"url": "https://api.call402.dev/v1/domain-expiry", "description": "Domain expiry (Call402)", "mimeType": "application/json"},
    "accepts": [{"scheme": "exact", "network": "eip155:8453", "amount": "10000",
                 "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", "payTo": "0x14c5049bd8ac5be2017f1913fb2ac146fe5afdd4",
                 "maxTimeoutSeconds": 120, "extra": {"name": "USDC", "version": "2"}}],
}


def b64(o):
    return base64.b64encode(json.dumps(o).encode()).decode()


class FakeAPI:
    """Mimics the gateway: unpaid -> 402, signature 'good' -> 200, empty body -> 400."""

    def __init__(self):
        self.calls = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content or b"{}")
        sig = req.headers.get("payment-signature")
        self.calls.append((req.url.path, body, sig))
        if not body:
            return httpx.Response(400, json={"ok": False, "code": "invalid_input", "message": "domain is required", "charged": False, "request_id": "req_400"})
        if not sig:
            return httpx.Response(402, headers={"payment-required": b64(PR), "x-request-id": "req_402"},
                                  json={"ok": False, "code": "payment_required", "charged": False, "price_usd": "0.010000", **PR})
        if sig != "good":
            return httpx.Response(402, headers={"payment-required": b64({**PR, "error": "verify_failed"})},
                                  json={"ok": False, "code": "verify_failed", "charged": False, **PR})
        return httpx.Response(200, headers={"payment-response": b64({"success": True, "transaction": "0xabc", "network": "eip155:8453"})},
                              json={"ok": True, "count": 1, "domain": {"domain": body.get("domain"), "registered": True}, "charged": True})


def client(api, signer=None):
    return Call402Client(payment_signer=signer, http_client=httpx.Client(transport=httpx.MockTransport(api)))


def test_catalog_has_the_32_live_tools_with_routes_and_prices():
    cat = {t["name"]: (t["route"], t["price_usd"]) for t in load_catalog()}
    assert cat == EXPECTED


def test_tool_list_builds_all_32():
    tools = get_call402_tools()
    assert sorted(t.name for t in tools) == sorted(EXPECTED)


def test_include_filters_and_rejects_unknown():
    assert [t.name for t in get_call402_tools(include=["domain_expiry"])] == ["domain_expiry"]
    with pytest.raises(ValueError):
        get_call402_tools(include=["not_a_tool"])


def test_unpaid_call_surfaces_402_and_is_not_charged():
    api = FakeAPI()
    with pytest.raises(Call402PaymentRequired) as ei:
        client(api).call("/v1/domain-expiry", {"domain": "example.com"})
    e = ei.value
    assert e.status == 402 and e.charged is False and e.code == "payment_required"
    assert e.payment_required["accepts"][0]["amount"] == "10000"
    assert e.request_id == "req_402"
    assert len(api.calls) == 1


def test_signer_gets_requirements_and_paid_retry_returns_200():
    api, seen = FakeAPI(), []
    def signer(pr):
        seen.append(pr)
        return "good"
    out = client(api, signer).call("/v1/domain-expiry", {"domain": "example.com"})
    assert out["ok"] is True and out["domain"]["domain"] == "example.com"
    assert out["payment_response"]["transaction"] == "0xabc"
    assert seen == [PR]
    assert [c[2] for c in api.calls] == [None, "good"]


def test_rejected_payment_still_raises_402():
    api = FakeAPI()
    with pytest.raises(Call402PaymentRequired) as ei:
        client(api, lambda pr: "bad").call("/v1/domain-expiry", {"domain": "example.com"})
    assert ei.value.code == "verify_failed" and ei.value.charged is False
    assert len(api.calls) == 2


def test_signer_declining_raises_402_without_retry():
    api = FakeAPI()
    with pytest.raises(Call402PaymentRequired):
        client(api, lambda pr: None).call("/v1/domain-expiry", {"domain": "example.com"})
    assert len(api.calls) == 1


def test_invalid_input_raises_400_not_charged_and_signer_not_called():
    api = FakeAPI()
    def signer(pr):
        raise AssertionError("must not sign on 400")
    with pytest.raises(Call402Error) as ei:
        client(api, signer).call("/v1/domain-expiry", {})
    assert not isinstance(ei.value, Call402PaymentRequired)
    assert ei.value.status == 400 and ei.value.charged is False


@pytest.mark.skipif(os.environ.get("CALL402_LIVE") != "1", reason="set CALL402_LIVE=1 for one unpaid production request")
def test_live_unpaid_request_returns_402_charged_false():
    with pytest.raises(Call402PaymentRequired) as ei:
        Call402Client().call("/v1/domain-expiry", {"domain": "example.com"})
    assert ei.value.charged is False
    acc = ei.value.payment_required["accepts"][0]
    assert acc["network"] == "eip155:8453" and acc["amount"] == "10000"
