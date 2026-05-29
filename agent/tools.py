"""Tools for the local AI agent."""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import qrcode
import requests
from dotenv import load_dotenv
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.tools import tool

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AGENT_DIR = Path(__file__).resolve().parent
MEMORY_FILE = AGENT_DIR / "memory.json"
REMINDERS_FILE = AGENT_DIR / "reminders.json"
QR_DIR = AGENT_DIR / "qr"

ALLOWED_COMMANDS = {
    "dir",
    "ls",
    "echo",
    "python",
    "pip",
    "whoami",
    "date",
    "get-date",
}

BLOCKED_PATTERNS = [
    r"\brm\b",
    r"\bdel\b",
    r"\brmdir\b",
    r"\bformat\b",
    r"\bshutdown\b",
    r"\|",
    r">>",
    r">",
    r";",
    r"&&",
    r"\|\|",
    r"\bcurl\b.*\|",
    r"\bwget\b",
    r"\bpowershell\b.*-enc",
    r"\bInvoke-Expression\b",
]

_ddg_search = DuckDuckGoSearchRun(max_results=5)


def _resolve_safe_path(path: str) -> Path:
    """Resolve path and ensure it stays within the project root."""
    candidate = (PROJECT_ROOT / path).resolve()
    if not str(candidate).startswith(str(PROJECT_ROOT.resolve())):
        raise ValueError("Access denied: path is outside the project directory.")
    return candidate


def _load_json_file(path: Path) -> list:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    return data if isinstance(data, list) else []


def _save_json_file(path: Path, data: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


@tool
def web_search(query: str) -> str:
    """Search the internet using DuckDuckGo. Use for current events, facts, and general information."""
    try:
        return _ddg_search.run(query)
    except Exception as exc:
        return f"Web search failed: {exc}"


@tool
def http_request(
    url: str,
    method: str = "GET",
    body: Optional[str] = None,
) -> str:
    """Send an HTTP request. method: GET or POST. body: optional JSON string for POST."""
    method = method.upper()
    if method not in {"GET", "POST"}:
        return "Only GET and POST methods are supported."

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return "Only http and https URLs are allowed."

    try:
        kwargs: dict = {"timeout": 15}
        if method == "POST" and body:
            kwargs["json"] = json.loads(body)
        response = requests.request(method, url, **kwargs)
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "")
        if "application/json" in content_type:
            return json.dumps(response.json(), ensure_ascii=False, indent=2)
        text = response.text
        return text[:4000] + ("..." if len(text) > 4000 else "")
    except Exception as exc:
        return f"HTTP request failed: {exc}"


@tool
def read_file(path: str) -> str:
    """Read a text file from the project directory. path is relative to project root."""
    try:
        file_path = _resolve_safe_path(path)
        if not file_path.exists():
            return f"File not found: {path}"
        if not file_path.is_file():
            return f"Not a file: {path}"
        content = file_path.read_text(encoding="utf-8")
        if len(content) > 8000:
            return content[:8000] + "\n... (truncated)"
        return content
    except Exception as exc:
        return f"Read failed: {exc}"


@tool
def write_file(path: str, content: str) -> str:
    """Write text to a file in the project directory. path is relative to project root."""
    try:
        file_path = _resolve_safe_path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return f"Successfully wrote {len(content)} characters to {path}"
    except Exception as exc:
        return f"Write failed: {exc}"


@tool
def run_terminal_command(command: str) -> str:
    """Run a safe terminal command. Only whitelisted read-only commands are allowed."""
    command = command.strip()
    if not command:
        return "Empty command."

    lowered = command.lower()
    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, lowered, re.IGNORECASE):
            return f"Command blocked for safety: {command}"

    base_cmd = lowered.split()[0]
    if base_cmd not in ALLOWED_COMMANDS:
        allowed = ", ".join(sorted(ALLOWED_COMMANDS))
        return f"Command not allowed. Allowed commands: {allowed}"

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=15,
            cwd=PROJECT_ROOT,
        )
        output = (result.stdout or "") + (result.stderr or "")
        output = output.strip() or "(no output)"
        if len(output) > 4000:
            output = output[:4000] + "\n... (truncated)"
        if result.returncode != 0:
            return f"Exit code {result.returncode}:\n{output}"
        return output
    except subprocess.TimeoutExpired:
        return "Command timed out after 15 seconds."
    except Exception as exc:
        return f"Command failed: {exc}"


@tool
def get_weather(city: str) -> str:
    """Get current weather for a city. Returns temperature, wind speed, and weather conditions."""
    try:
        geo_url = "https://geocoding-api.open-meteo.com/v1/search"
        geo_resp = requests.get(
            geo_url,
            params={"name": city, "count": 1, "language": "ru", "format": "json"},
            timeout=15,
        )
        geo_resp.raise_for_status()
        geo_data = geo_resp.json()

        results = geo_data.get("results") or []
        if not results:
            return f"City not found: {city}"

        location = results[0]
        lat = location["latitude"]
        lon = location["longitude"]
        name = location.get("name", city)
        country = location.get("country", "")

        weather_url = "https://api.open-meteo.com/v1/forecast"
        weather_resp = requests.get(
            weather_url,
            params={"latitude": lat, "longitude": lon, "current_weather": "true"},
            timeout=15,
        )
        weather_resp.raise_for_status()
        current = weather_resp.json().get("current_weather", {})

        temp = current.get("temperature")
        wind = current.get("windspeed")
        code = current.get("weathercode")
        time = current.get("time", "")

        conditions = {
            0: "clear sky",
            1: "mainly clear",
            2: "partly cloudy",
            3: "overcast",
            45: "fog",
            48: "depositing rime fog",
            51: "light drizzle",
            61: "rain",
            63: "moderate rain",
            65: "heavy rain",
            71: "snow",
            80: "rain showers",
            95: "thunderstorm",
        }
        condition = conditions.get(code, f"weather code {code}")

        return (
            f"Weather in {name}, {country}:\n"
            f"- Temperature: {temp}°C\n"
            f"- Wind: {wind} km/h\n"
            f"- Conditions: {condition}\n"
            f"- Updated: {time}"
        )
    except Exception as exc:
        return f"Weather lookup failed: {exc}"


@tool
def get_crypto_price(coin: str, currency: str = "usd") -> str:
    """Get cryptocurrency price from CoinGecko. coin: e.g. bitcoin, ethereum. currency: usd, eur, rub."""
    coin = coin.lower().strip()
    currency = currency.lower().strip()
    try:
        url = "https://api.coingecko.com/api/v3/simple/price"
        response = requests.get(
            url,
            params={"ids": coin, "vs_currencies": currency},
            timeout=15,
        )
        if response.status_code == 429:
            return "CoinGecko rate limit reached. Please try again in a minute."
        response.raise_for_status()
        data = response.json()
        if coin not in data:
            return f"Cryptocurrency not found: {coin}"
        price = data[coin].get(currency)
        if price is None:
            return f"Currency not found: {currency}"
        return f"1 {coin} = {price} {currency.upper()}"
    except Exception as exc:
        return f"Crypto price lookup failed: {exc}"


@tool
def save_conversation_summary(summary: str) -> str:
    """Save a short summary of the conversation to long-term memory."""
    try:
        entries = _load_json_file(MEMORY_FILE)
        entries.append(
            {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "summary": summary,
            }
        )
        _save_json_file(MEMORY_FILE, entries)
        return "Summary saved to memory."
    except Exception as exc:
        return f"Failed to save summary: {exc}"


@tool
def generate_qr_code(text: str, filename: str = "qrcode.png") -> str:
    """Generate a QR code PNG image from text or URL. Saves to agent/qr/ directory."""
    try:
        QR_DIR.mkdir(parents=True, exist_ok=True)
        if not filename.lower().endswith(".png"):
            filename = f"{filename}.png"
        safe_name = re.sub(r"[^\w.\-]", "_", filename)
        output_path = QR_DIR / safe_name

        img = qrcode.make(text)
        img.save(output_path)
        return f"QR code saved to {output_path.relative_to(PROJECT_ROOT)}"
    except Exception as exc:
        return f"QR code generation failed: {exc}"


@tool
def add_reminder(text: str, datetime_str: str) -> str:
    """Add a reminder. datetime_str format: YYYY-MM-DD HH:MM (e.g. 2026-05-30 10:00)."""
    try:
        parsed_dt = datetime.strptime(datetime_str.strip(), "%Y-%m-%d %H:%M")
        reminders = _load_json_file(REMINDERS_FILE)
        reminder = {
            "id": len(reminders) + 1,
            "text": text,
            "datetime": parsed_dt.isoformat(timespec="minutes"),
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        reminders.append(reminder)
        _save_json_file(REMINDERS_FILE, reminders)
        return f"Reminder added (#{reminder['id']}): {text} at {datetime_str}"
    except ValueError:
        return "Invalid datetime format. Use YYYY-MM-DD HH:MM (e.g. 2026-05-30 10:00)."
    except Exception as exc:
        return f"Failed to add reminder: {exc}"


@tool
def list_reminders() -> str:
    """List all saved reminders."""
    try:
        reminders = _load_json_file(REMINDERS_FILE)
        if not reminders:
            return "No reminders saved."
        lines = []
        for item in reminders:
            lines.append(
                f"#{item.get('id', '?')}: {item.get('text')} — {item.get('datetime', '')}"
            )
        return "\n".join(lines)
    except Exception as exc:
        return f"Failed to list reminders: {exc}"


def get_all_tools() -> list:
    """Return all registered tools for the agent."""
    return [
        web_search,
        http_request,
        read_file,
        write_file,
        run_terminal_command,
        get_weather,
        get_crypto_price,
        save_conversation_summary,
        generate_qr_code,
        add_reminder,
        list_reminders,
    ]
