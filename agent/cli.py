"""Ask the agent from the command line.

    python -m agent.cli "كم عدد الصيدليات في البيرة؟"
    python -m agent.cli --point 31.9038 35.2034 --radius 500 "ما هي المدارس ضمن 500 متر من هذه النقطة؟"
    python -m agent.cli --lang en "How many pharmacies are in Al-Bireh?"
    python -m agent.cli            (interactive: follow-up questions keep the study area)
The reply language follows the question (Arabic letters -> Arabic) unless --lang is given.
"""
import argparse
import sys

from agent.agent import PalGISAgent
from agent.mcp_hub import MCPHub
from agent.session import Session, detect_language


def print_result(result: dict) -> None:
    if result["notice"]:
        print(result["notice"])
    print("\n" + result["answer"] + "\n")
    print(f"--- {len(result['tool_log'])} tool calls, {result['seconds']} s, model {result['model']}")
    for e in result["tool_log"]:
        print(f"  [{e['server']}] {e['tool']} {e['inputs'][:100]} -> {e['result'][:120]} ({e['duration_s']} s)")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="PalGIS Assistant (command line)")
    p.add_argument("question", nargs="*")
    p.add_argument("--point", nargs=2, type=float, metavar=("LAT", "LON"))
    p.add_argument("--radius", type=int, default=500)
    p.add_argument("--locality", help="start with this locality as the study area")
    p.add_argument("--lang", choices=["ar", "en"], help="reply language (default: same as the question)")
    args = p.parse_args()

    print("Starting MCP servers...")
    hub = MCPHub()
    print("Servers:", hub.status)
    agent, session = PalGISAgent(hub), Session(default_radius_m=args.radius)
    if args.point:
        session.set_point(*args.point, radius_m=args.radius)

    if args.question:
        q = " ".join(args.question)
        session.language = args.lang or detect_language(q)
        if args.locality:
            q = f"المنطقة: {args.locality}. {q}"
        print_result(agent.ask(session, q))
        return
    while True:  # interactive mode
        try:
            q = input("سؤال> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q:
            session.language = args.lang or detect_language(q)
            print_result(agent.ask(session, q))


if __name__ == "__main__":
    main()
