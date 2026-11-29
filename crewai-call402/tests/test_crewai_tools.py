import json

import pytest
from crewai.tools import BaseTool
from pydantic import ValidationError

from crewai_call402 import Call402PaymentRequired, get_call402_tools
from test_client import FakeAPI, client


def test_tools_are_crewai_tools_with_args_models():
    tools = get_call402_tools()
    assert all(isinstance(t, BaseTool) for t in tools)
    t = next(t for t in tools if t.name == "company_jobs")
    props = t.args_schema.model_json_schema()["properties"]
    assert "companies" in props and "limit" in props
    assert t.route == "/v1/jobs" and t.price_usd == "0.010000"


def test_args_model_enforces_required_fields():
    t = next(t for t in get_call402_tools() if t.name == "domain_expiry")
    with pytest.raises(ValidationError):
        t.args_schema()
    assert t.args_schema(domain="example.com").domain == "example.com"


def test_unpaid_run_raises_402():
    [t] = get_call402_tools(include=["domain_expiry"], client=client(FakeAPI()))
    with pytest.raises(Call402PaymentRequired) as ei:
        t.run(domain="example.com")
    assert ei.value.charged is False


def test_paid_run_returns_json_string_and_drops_none_args():
    api = FakeAPI()
    [t] = get_call402_tools(include=["company_profile"], client=client(api, lambda pr: "good"))
    out = json.loads(t.run(domain="example.com", pages_per_domain=None))
    assert out["ok"] is True
    assert api.calls[-1][1] == {"domain": "example.com"}
