"""Human CLI: ask the agent, query the semantic layer, inspect the graph.

  python -m app.cli ask "How many open events are there?"
  python -m app.cli metrics
  python -m app.cli metric open_event_count --group severity
  python -m app.cli entity GEO-04
"""
import argparse
import json

from .agent import OpsAgent


def main():
    parser = argparse.ArgumentParser(prog="geothermal-ops-agent")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_ask = sub.add_parser("ask")
    p_ask.add_argument("question")
    sub.add_parser("metrics")
    p_metric = sub.add_parser("metric")
    p_metric.add_argument("name")
    p_metric.add_argument("--group", action="append", default=[])
    p_ent = sub.add_parser("entity")
    p_ent.add_argument("entity_id")
    args = parser.parse_args()

    agent = OpsAgent()
    if args.cmd == "ask":
        run = agent.run(args.question)
        print(run["answer"])
        print(f"\n[tools: {', '.join(run['tools_called'])} | "
              f"latency {run['trace']['total_latency_ms']} ms | cost $0.00]")
    elif args.cmd == "metrics":
        print(json.dumps(agent.semantic.list_metrics(), indent=2))
    elif args.cmd == "metric":
        print(json.dumps(agent.tool_query_metric(args.name, group_by=args.group), indent=2))
    elif args.cmd == "entity":
        print(json.dumps(agent.tool_graph_context(args.entity_id), indent=2, default=str))


if __name__ == "__main__":
    main()
