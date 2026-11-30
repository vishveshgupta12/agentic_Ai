"""Groq-powered ReAct loop for fixing the isolated sample repository."""

from __future__ import annotations

import json

from dotenv import load_dotenv
from groq import Groq

if __package__:
    from . import tools
else:
    import tools


MODEL = "openai/gpt-oss-20b"
MAX_TURNS = 10

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List every file in the sample repository.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a sample-repo file with line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path relative to sample-repo.",
                    }
                },
                "required": ["file_path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write code to a file inside sample-repo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path relative to sample-repo.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Complete new contents of the file.",
                    },
                },
                "required": ["file_path", "content"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_tests",
            "description": "Run the pytest suite in sample-repo.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish",
            "description": "Finish the task and return a summary to the user.",
            "parameters": {
                "type": "object",
                "properties": {
                    "final_summary": {
                        "type": "string",
                        "description": "Concise result and test status.",
                    }
                },
                "required": ["final_summary"],
                "additionalProperties": False,
            },
        },
    },
]


def _execute_tool(name: str, arguments_json: str) -> tuple[str | None, str]:
    """Run one registered workspace function and serialize its result."""
    arguments = json.loads(arguments_json or "{}")
    if not isinstance(arguments, dict):
        raise ValueError(f"Arguments for {name} must be a JSON object.")

    if name == "list_files":
        if arguments:
            raise ValueError("list_files does not accept arguments.")
        return None, json.dumps(tools.list_files(), ensure_ascii=False)
    if name == "read_file":
        result = tools.read_file(arguments["file_path"])
        return None, result
    if name == "write_file":
        result = tools.write_file(arguments["file_path"], arguments["content"])
        return None, result
    if name == "run_tests":
        if arguments:
            raise ValueError("run_tests does not accept arguments.")
        return None, json.dumps(tools.run_tests(), ensure_ascii=False)
    if name == "finish":
        return arguments["final_summary"], ""

    raise ValueError(f"Groq requested an unregistered tool: {name}")


def run_agent(bug_report: str) -> str:
    """Run a bounded ReAct loop using Groq's native function calling."""
    load_dotenv()
    client = Groq()
    messages = [
        {
            "role": "system",
            "content": (
                "You are RepoOps Studio, a bug-fixing agent operating only on "
                "sample-repo through the registered functions. Inspect the "
                "code and tests, make the smallest suitable fix, and verify "
                "it with run_tests. Call exactly one function at a time. "
                "Never claim verification unless run_tests reports success. "
                "Use finish when complete or when you cannot proceed."
            ),
        },
        {"role": "user", "content": f"Bug report: {bug_report}"},
    ]
    previous_action: tuple[str, str] | None = None

    for turn_number in range(1, MAX_TURNS + 1):
        print(f"\n--- Turn {turn_number}/{MAX_TURNS} ---", flush=True)
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
            parallel_tool_calls=False,
            temperature=0.0,
        )
        if not response.choices:
            raise RuntimeError("Groq returned no response choices.")

        message = response.choices[0].message
        if not message.tool_calls:
            if message.content:
                print(message.content, flush=True)
                return message.content
            raise RuntimeError("Groq returned neither a tool call nor a response.")

        if len(message.tool_calls) != 1:
            raise RuntimeError("Groq returned more than one tool call in a turn.")

        tool_call = message.tool_calls[0]
        action = (tool_call.function.name, tool_call.function.arguments)
        if action == previous_action:
            result = "Halted: Agent repeated the same tool action consecutively."
            print(result, flush=True)
            return result
        previous_action = action

        print(
            f"Action: {tool_call.function.name} "
            f"{tool_call.function.arguments}",
            flush=True,
        )
        messages.append(message.model_dump(exclude_none=True))
        final_summary, observation = _execute_tool(*action)
        if final_summary is not None:
            print(f"\nFinal Summary:\n{final_summary}", flush=True)
            return final_summary

        print(f"Observation: {observation}", flush=True)
        messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": tool_call.function.name,
                "content": observation,
            }
        )

    result = f"Stopped after reaching the {MAX_TURNS}-turn limit."
    print(result, flush=True)
    return result


if __name__ == "__main__":
    run_agent(
        "Customers report that promo code SAVE20 doesn't work on $60 orders "
        "or when typed in lowercase. Find and fix the bug, and verify all "
        "tests pass."
    )
