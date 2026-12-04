import json

from app import mcp_server


def rpc(method, params=None, rid=1):
    req = {"jsonrpc": "2.0", "id": rid, "method": method}
    if params is not None:
        req["params"] = params
    return mcp_server.handle_request(req)


def call(name, args):
    resp = rpc("tools/call", {"name": name, "arguments": args})
    return resp["result"]


def test_initialize_and_tools_list():
    init = rpc("initialize")
    assert init["result"]["serverInfo"]["name"] == "geothermal-ops-agent"
    tools = rpc("tools/list")["result"]["tools"]
    names = {t["name"] for t in tools}
    assert names == {"search_documents", "get_entity_context", "list_metrics",
                     "query_metric", "get_historian", "propose_action"}


def test_query_metric_tool_is_governed():
    out = call("query_metric", {"name": "well_count", "group_by": ["pad_id"]})
    payload = json.loads(out["content"][0]["text"])
    assert payload["metric"] == "well_count"
    assert {r["pad_id"]: r["value"] for r in payload["rows"]}["PAD-N1"] == 4


def test_unknown_metric_tool_returns_error_not_crash():
    out = call("query_metric", {"name": "drop_tables"})
    assert out.get("isError") is True


def test_propose_action_tool_never_executes():
    out = call("propose_action", {"action": "create_work_order", "target_id": "EQ-SEP1"})
    payload = json.loads(out["content"][0]["text"])
    assert payload["decision"] == "allow"
    assert payload["executed"] is False


def test_entity_context_tool():
    out = call("get_entity_context", {"entity_id": "GEO-09"})
    payload = json.loads(out["content"][0]["text"])
    assert payload["kind"] == "well"
    assert "EQ-BOP1" in payload["neighbours"]["equipment"]


def test_unknown_method_is_jsonrpc_error():
    resp = rpc("bogus/method")
    assert resp["error"]["code"] == -32601
