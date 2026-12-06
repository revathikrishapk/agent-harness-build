import json
import sys
from pathlib import Path
from openai import OpenAI

sys.stdout.reconfigure(encoding="utf-8")

client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
MODEL = "qwen3:8b"

WORKSPACE = (Path(__file__).parent / "workspace").resolve()
WORKSPACE.mkdir(exist_ok=True)


def _safe_workspace_path(filename: str) -> Path:
    target = (WORKSPACE / filename).resolve()
    if target == WORKSPACE or WORKSPACE not in target.parents:
        raise ValueError(f"Invalid filename outside workspace: {filename}")
    return target


def list_files() -> str:
    """List the files in the assistant's workspace folder."""
    files = sorted(p.name for p in WORKSPACE.iterdir() if p.is_file())
    return "\n".join(files) or "(empty)"


def read_files(filename: str) -> str:
    """Read a file from the workspace folder."""
    try:
        path = _safe_workspace_path(filename)
    except ValueError as exc:
        return f"error: {exc}"
    if not path.is_file():
        return f"error: no file named {filename}"
    return path.read_text(encoding="utf-8")


def write_files(filename: str, content: str) -> str:
    """Write (or overwrite) a file in the workspace folder."""
    try:
        path = _safe_workspace_path(filename)
    except ValueError as exc:
        return f"error: {exc}"
    path.write_text(content, encoding="utf-8")
    return f"wrote {filename}"


TOOLS = {
    "list_files": list_files,
    "read_files": read_files,
    "write_files": write_files,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List the files in the user's workspace folder.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_files",
            "description": "Read one file from the user's workspace folder.",
            "parameters": {
                "type": "object",
                "properties": {"filename": {"type": "string"}},
                "required": ["filename"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_files",
            "description": "Write or overwrite a file in the user's workspace folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["filename", "content"],
            },
        },
    },
]


def run_agent(user_message: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful personal assistant. "
                "Use your file tools whenever you need to list, read, or write files in the workspace."
            ),
        },
        {"role": "user", "content": user_message},
    ]

    while True:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_SCHEMAS,
        )
        message = response.choices[0].message

        if not message.tool_calls:
            return message.content or ""

        messages.append(message)
        for call in message.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}

            if not isinstance(args, dict):
                args = {}

            print(f"[tool] {call.function.name}({args})")
            tool_fn = TOOLS.get(call.function.name)
            if not tool_fn:
                result = f"error: unknown tool {call.function.name}"
            else:
                try:
                    result = tool_fn(**args)
                except TypeError as exc:
                    result = f"error: invalid arguments for {call.function.name}: {exc}"

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": str(result),
                }
            )


if __name__ == "__main__":
    print(f"v2 assistant ({MODEL}) - ctrl+c to quit")
    try:
        while True:
            question = input("\nyou: ")
            print("\nassistant:", run_agent(question))
    except (EOFError, KeyboardInterrupt):
        print("\nbye!")