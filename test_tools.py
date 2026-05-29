"""Smoke tests for agent tools (no LLM required)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
AGENT_DIR = PROJECT_ROOT / "agent"
sys.path.insert(0, str(AGENT_DIR))

from tools import (  # noqa: E402
    add_reminder,
    generate_qr_code,
    get_crypto_price,
    get_weather,
    list_reminders,
    read_file,
    run_terminal_command,
    write_file,
)


def check(name: str, result: str, must_contain: str | None = None) -> bool:
    ok = bool(result) and not result.lower().startswith(("failed", "error", "command blocked"))
    if must_contain:
        ok = ok and must_contain.lower() in result.lower()
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {name}")
    print(f"       {result[:120]}")
    return ok


def main() -> int:
    passed = 0
    total = 0

    tests = [
        ("get_weather", get_weather.invoke({"city": "Moscow"}), "°C"),
        ("get_crypto_price", get_crypto_price.invoke({"coin": "bitcoin", "currency": "usd"}), "bitcoin"),
        ("read_file", read_file.invoke({"path": "agent/memory.json"}), "["),
        ("write_file", write_file.invoke({"path": "agent/test_output.txt", "content": "test"}), "Successfully"),
        ("run_terminal_command", run_terminal_command.invoke({"command": "python --version"}), "Python"),
        ("generate_qr_code", generate_qr_code.invoke({"text": "https://example.com", "filename": "test_qr.png"}), "QR code saved"),
        ("add_reminder", add_reminder.invoke({"text": "Test reminder", "datetime_str": "2026-05-30 10:00"}), "Reminder added"),
        ("list_reminders", list_reminders.invoke({}), "Test reminder"),
    ]

    for name, result, must_contain in tests:
        total += 1
        if check(name, result, must_contain):
            passed += 1

    memory_path = AGENT_DIR / "memory.json"
    if memory_path.exists():
        data = json.loads(memory_path.read_text(encoding="utf-8"))
        total += 1
        if isinstance(data, list):
            print("[PASS] memory.json valid JSON list")
            passed += 1
        else:
            print("[FAIL] memory.json invalid format")

    print(f"\nResults: {passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
