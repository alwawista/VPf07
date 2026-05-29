"""CLI entry point for the local AI agent."""

from __future__ import annotations

import sys
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = AGENT_DIR.parent

sys.path.insert(0, str(AGENT_DIR))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

from agent import create_llm, run_agent


def main() -> None:
    print("=" * 50)
    print("  Local AI Agent (ProxyAPI + LangChain)")
    print("=" * 50)
    print("Type your question or command. Exit: exit / quit / выход")
    print()

    try:
        create_llm()
    except ValueError as exc:
        print(f"Configuration error: {exc}")
        sys.exit(1)

    while True:
        try:
            user_input = input("Agent> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input.lower() in {"exit", "quit", "выход", "q"}:
            print("Goodbye!")
            break

        try:
            response = run_agent(user_input)
            print(f"\n{response}\n")
        except Exception as exc:
            print(f"\nError: {exc}\n")


if __name__ == "__main__":
    main()
