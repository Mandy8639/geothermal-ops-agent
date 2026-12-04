"""MCP server exposing governed access to the geothermal ops data.

Follows the pattern of Mani's reliable-gate MCP server: a stdlib
JSON-RPC 2.0 stdio server implementing initialize / tools/list /
tools/call. Every tool is backed by the semantic layer, the knowledge
graph, or hybrid retrieval — there is no raw-table tool. The only
write-shaped tool, propose_action, returns a gate decision and can
never execute a write.
"""
import json
import sys

from .agent import OpsAgent

_agent = None


def agent():
    global _agent
    if _agent is None:
        _agent = OpsAgent()
    return _agent


TOOLS = [
    {
        "name": "search_documents",
        "description": "Hybrid (vector + keyword) search over the geothermal operations document corpus, with graph-aware grounding.",
        "inputSchema": {"type": "object", "properties": {
            "query": {"type": "string"}, "top_k": {"type": "integer", "default": 5}},
            "required": ["query"]},
    },
    {
        "name": "get_entity_context",
        "description": "Knowledge-graph context for a well, pad, asset, equipment item, event or document id.",
        "inputSchema": {"type": "object", "properties": {
            "entity_id": {"type": "string"}}, "required": ["entity_id"]},
    },
    {
        "name": "list_metrics",
        "description": "List the governed semantic-layer metrics available for querying.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "query_metric",
        "description": "Query a semantic-layer metric by name (governed; no raw table access).",
        "inputSchema": {"type": "object", "properties": {
            "name": {"type": "string"},
            "group_by": {"type": "array", "items": {"type": "string"}},
            "filters": {"type": "object"}}, "required": ["name"]},
    },
    {
        "name": "get_historian",
        "description": "Time-series historian rows (temperature, pressure, flow) for one well.",
        "inputSchema": {"type": "object", "properties": {
            "well_id": {"type": "string"}}, "required": ["well_id"]},
    },
    {
        "name": "propose_action",
        "description": "Propose a write action to the human-in-the-loop gate. Returns the gate decision (allow/hold/block). Never executes a write.",
        "inputSchema": {"type": "object", "properties": {
            "action": {"type": "string"}, "target_id": {"type": "string"},
            "params": {"type": "object"}}, "required": ["action", "target_id"]},
    },
]


def call_tool(name, args):
    a = agent()
    if name == "search_documents":
        return a.tool_search_documents(args["query"], top_k=args.get("top_k", 5))
    if name == "get_entity_context":
        ctx = a.tool_graph_context(args["entity_id"])
        if ctx is None:
            raise ValueError(f"unknown entity {args['entity_id']}")
        return ctx
    if name == "list_metrics":
        return a.semantic.list_metrics()
    if name == "query_metric":
        return a.tool_query_metric(args["name"], group_by=args.get("group_by"),
                                   filters=args.get("filters"))
    if name == "get_historian":
        return a.tool_historian(args["well_id"])
    if name == "propose_action":
        return a.tool_propose_action(args["action"], args["target_id"], args.get("params"))
    raise ValueError(f"unknown tool {name}")


def handle_request(req):
    method = req.get("method")
    rid = req.get("id")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05",
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "geothermal-ops-agent", "version": "0.1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = req.get("params", {})
        try:
            out = call_tool(params.get("name"), params.get("arguments", {}))
            result = {"content": [{"type": "text", "text": json.dumps(out, default=str)}]}
        except Exception as exc:  # surfaced as an MCP tool error, not a crash
            result = {"content": [{"type": "text", "text": f"error: {exc}"}],
                      "isError": True}
    elif method and method.startswith("notifications/"):
        return None
    else:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": f"method not found: {method}"}}
    if rid is None:
        return None
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
