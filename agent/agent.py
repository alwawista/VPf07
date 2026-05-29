"""Agent logic: ReAct agent with ProxyAPI and conversation memory."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import AgentExecutor, create_react_agent
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI

from tools import MEMORY_FILE, get_all_tools

load_dotenv()

AGENT_DIR = Path(__file__).resolve().parent
MEMORY_CONTEXT_LIMIT = 5

SYSTEM_INSTRUCTIONS = """You are a helpful local AI assistant running on the user's computer.

You have access to these tools:
- web_search: search the internet (DuckDuckGo)
- http_request: call external HTTP APIs
- read_file / write_file: read and write files within the project
- run_terminal_command: run safe read-only terminal commands
- get_weather: current weather for any city
- get_crypto_price: cryptocurrency prices (CoinGecko)
- save_conversation_summary: save important context to long-term memory
- generate_qr_code: create QR code images
- add_reminder / list_reminders: manage reminders

Behavior rules:
1. Analyze the user's task and pick the most appropriate tool.
2. If the request lacks required details (city name, coin, file path, etc.), ask a clarifying question.
3. Give clear, structured answers in the user's language.
4. After completing a meaningful task, call save_conversation_summary with a brief summary.
5. Never attempt destructive operations or access files outside the project.

Previous conversation context:
{memory_context}
"""


def _load_memory_context(limit: int = MEMORY_CONTEXT_LIMIT) -> str:
    if not MEMORY_FILE.exists():
        return "No previous context."
    try:
        with MEMORY_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, OSError):
        return "No previous context."

    if not isinstance(data, list) or not data:
        return "No previous context."

    recent = data[-limit:]
    lines = []
    for entry in recent:
        if "user" in entry and "assistant" in entry:
            lines.append(f"- User: {entry['user']}")
            lines.append(f"  Assistant: {entry['assistant'][:200]}")
        elif "summary" in entry:
            lines.append(f"- Summary: {entry['summary']}")
    return "\n".join(lines) if lines else "No previous context."


def save_dialog_entry(user_input: str, assistant_output: str) -> None:
    """Persist the latest exchange to memory.json."""
    entries = []
    if MEMORY_FILE.exists():
        try:
            with MEMORY_FILE.open("r", encoding="utf-8") as file:
                entries = json.load(file)
            if not isinstance(entries, list):
                entries = []
        except (json.JSONDecodeError, OSError):
            entries = []

    entries.append(
        {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "user": user_input,
            "assistant": assistant_output,
            "summary": assistant_output[:300],
        }
    )

    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with MEMORY_FILE.open("w", encoding="utf-8") as file:
        json.dump(entries, file, ensure_ascii=False, indent=2)


def create_llm() -> ChatOpenAI:
    api_key = os.getenv("PROXY_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "PROXY_API_KEY is not set. Copy EnvExample to .env and add your ProxyAPI key."
        )

    return ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        api_key=api_key,
        base_url=os.getenv("OPENAI_API_BASE", "https://api.proxyapi.ru/openai/v1"),
        temperature=0,
    )


def build_agent_executor() -> AgentExecutor:
    llm = create_llm()
    tools = get_all_tools()
    memory_context = _load_memory_context()

    prompt_text = (
        SYSTEM_INSTRUCTIONS.format(memory_context=memory_context)
        + """

Answer the following questions as best you can. You have access to the following tools:

{tools}

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought: {agent_scratchpad}"""
    )

    prompt = PromptTemplate.from_template(prompt_text)

    agent = create_react_agent(llm, tools, prompt)
    return AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
        max_iterations=10,
        handle_parsing_errors=True,
        return_intermediate_steps=False,
    )


def run_agent(user_input: str) -> str:
    executor = build_agent_executor()
    result = executor.invoke({"input": user_input})
    output = result.get("output", "No response generated.")
    save_dialog_entry(user_input, output)
    return output
