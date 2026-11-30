"""Groq-powered ReAct loop for fixing the isolated sample repository."""

from __future__ import annotations

import json
import os
import time
from typing import Literal

from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, ConfigDict, Field

if __package__:
    from . import tools
else:
    import tools


MODEL = "openai/gpt-oss-20b"
MAX_TURNS = 10
REQUEST_TIMEOUT_SECONDS = 60


class AgentDecision(BaseModel):
    """One structured tool choice from the agent."""

    model_config = ConfigDict(extra="forbid", strict=True)

    thought: str = Field(description="Brief rationale for the next action.")
    tool_name: Literal[
        "list_files", "read_file", "write_file", "run_tests", "finish"
    ]
    file_path: str | None = None
    content: str | None = None
    final_summary: str | None = None


def _token_count(value: int | None) -> str:
    return str(value) if value is not None else "unavailable"


def _response_schema() -> dict[str, object]:
    """Build the strict schema Groq requires, including nullable fields."""
    schema = AgentDecision.model_json_schema()
    schema["required"] = list(schema["properties"])
    for property_schema in schema["properties"].values():
        property_schema.pop("default", None)
    return schema


def run_agent(bug_report: str) -> str:
    """Run the bounded ReAct loop and return its final summary."""
    load_dotenv()
    print(f"Starting RepoOps Studio with {MODEL}.", flush=True)
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Add a newly rotated Groq API key to .env; "
            "GEMINI_API_KEY is not used by this agent."
        )
    client = Groq(
        api_key=api_key,
        timeout=REQUEST_TIMEOUT_SECONDS,
        max_retries=0,
    )
    messages = [
        {
            "role": "system",
            "content": (
                "You are RepoOps Studio, a bug-fixing agent operating only on "
                "the sample-repo workspace through the supplied tools. Inspect "
                "the code and tests, make the smallest suitable fix, and run "
                "the tests. Choose exactly one tool per turn. The thought "
                "field must contain a brief action rationale, not private "
                "step-by-step reasoning. Never claim verification unless "
                "run_tests reports success. Finish after verification or "
                "explain why you could not verify."
            ),
        },
        {"role": "user", "content": f"Bug report: {bug_report}"},
    ]
    previous_action: tuple[str, str | None, str | None] | None = None

    for turn_number in range(1, MAX_TURNS + 1):
        response = None
        started_at = time.perf_counter()
        print(f"Turn {turn_number}/{MAX_TURNS}: waiting for Groq...", flush=True)
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "agent_decision",
                        "strict": True,
                        "schema": _response_schema(),
                    },
                },
            )
        finally:
            latency_ms = (time.perf_counter() - started_at) * 1000
            usage = response.usage if response is not None else None
            input_tokens = getattr(usage, "prompt_tokens", None) if usage else None
            output_tokens = (
                getattr(usage, "completion_tokens", None) if usage else None
            )
            print(
                f"Turn {turn_number}: input_tokens={_token_count(input_tokens)}, "
                f"output_tokens={_token_count(output_tokens)}, "
                f"latency_ms={latency_ms:.1f}"
            )

        if response is None or not response.choices:
            raise RuntimeError("Groq returned no response choices.")
        response_text = response.choices[0].message.content
        if not response_text:
            raise RuntimeError("Groq returned an empty response.")

        decision = AgentDecision.model_validate_json(response_text)
        print(f"  -> Action: {decision.tool_name} | Thought: {decision.thought}")

        action = (decision.tool_name, decision.file_path, decision.content)
        if action == previous_action:
            message = (
                "Halted: the same tool action was requested on consecutive turns."
            )
            print(message)
            return message
        previous_action = action
        messages.append({"role": "assistant", "content": response_text})

        if decision.tool_name == "finish":
            summary = decision.final_summary or "Agent finished without a summary."
            print(f"\nFinal Summary:\n{summary}")
            return summary

        if decision.tool_name == "list_files":
            observation = tools.list_files()
        elif decision.tool_name == "read_file":
            if decision.file_path is None:
                raise ValueError("read_file requires file_path.")
            observation = tools.read_file(decision.file_path)
        elif decision.tool_name == "write_file":
            if decision.file_path is None or decision.content is None:
                raise ValueError("write_file requires file_path and content.")
            observation = tools.write_file(decision.file_path, decision.content)
        else:
            observation = tools.run_tests()

        print(
            f"  Observation: {json.dumps(observation, ensure_ascii=False)}",
            flush=True,
        )
        messages.append(
            {
                "role": "user",
                "content": (
                    f"Action: {decision.tool_name}; "
                    f"file_path={decision.file_path!r}\n"
                    f"Observation: {json.dumps(observation, ensure_ascii=False)}"
                ),
            }
        )

    message = f"Stopped after reaching the {MAX_TURNS}-turn limit."
    print(message)
    return message


if __name__ == "__main__":
    run_agent(
        "Customers report that promo code SAVE20 doesn't work on $60 orders "
        "or when typed in lowercase. Find and fix the bug, and verify all "
        "tests pass."
    )