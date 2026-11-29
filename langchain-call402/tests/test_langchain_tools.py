import json

import httpx
import pytest
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool

from langchain_call402 import Call402PaymentRequired, Call402ToolException, get_call402_tools
from test_client import FakeAPI, client


def test_tools_are_langchain_tools_with_json_schemas():
    tools = get_call402_tools()
    assert all(isinstance(t, BaseTool) for t in tools)
    spec = convert_to_openai_tool(next(t for t in tools if t.name == "domain_expiry"))
    assert spec["function"]["name"] == "domain_expiry"
    assert "domain" in spec["function"]["parameters"]["properties"]
    assert next(t for t in tools if t.name == "hiring_summary").metadata["call402_price_usd"] == "0.020000"


def test_unpaid_invoke_raises_tool_exception_with_402():
    api = FakeAPI()
    [t] = get_call402_tools(include=["domain_expiry"], client=client(api))
    with pytest.raises(Call402ToolException) as ei:
        t.invoke({"domain": "example.com"})
    assert isinstance(ei.value.error, Call402PaymentRequired)
    assert '"charged": false' in str(ei.value)


def test_handle_errors_returns_402_text_to_agent():
    [t] = get_call402_tools(include=["domain_expiry"], client=client(FakeAPI()), handle_errors=True)
    out = t.invoke({"domain": "example.com"})
    assert "402" in out and "payment_required" in out and "accepts" in out


def test_paid_invoke_returns_result():
    [t] = get_call402_tools(include=["domain_expiry"], client=client(FakeAPI(), lambda pr: "good"))
    out = t.invoke({"domain": "example.com"})
    assert out["ok"] is True and out["payment_response"]["success"] is True
