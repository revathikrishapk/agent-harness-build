import sys
sys.stdout.reconfigure(encoding="utf-8")

import asyncio
import json
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from openai import AsyncOpenAI

client = AsyncOpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
MODEL = "qwen3:8b"

WORKSPACE = Path(__file__).parent / "workspace"
WORKSPACE.mkdir(exist_ok=True)

# EACH SERVER IS A COMMAND TO LAUNCH
MCP_SERVERS = {
    "time": StdioServerParameters(command="uvx", args=["mcp-server-time"]),
    "fetch": StdioServerParameters(command="uvx", args=["mcp-server-fetch"]),
}

# local tools

def list_files() -> str:
    return "\n".join(p.name for p in WORKSPACE.iterdir()) or "(empty)"

def read_file(filename: str) -> str:
    path = WORKSPACE / filename
    return path.read_text(encoding="utf-8") if path.is_file() else f"error:no {filename}"

TOOLS = {
    "list_files": list_files,
    "read_file": read_file,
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
            "name": "read_file",
            "description": "Read one file from the user's workspace folder.",
            "parameters": {
                "type": "object",
                "properties": {"filename": {"type": "string"}},
                "required": ["filename"],
            },
        },
    },
]

# mcp component
# which MCP server owns each remote tool (tool name -> live session)
mcp_sessions: dict[str, ClientSession] = {}

async def connect_mcp(stack: AsyncExitStack):
    """Launch each MCP server and merge its tools into TOOL_SCHEMAS."""
    for name, params in MCP_SERVERS.items():
        read, write = await stack.enter_async_context(stdio_client(params))
        session = await stack.enter_async_context(ClientSession(read, write))
        await session.initialize()

        tools = (await session.list_tools()).tools
        for tool in tools:
            mcp_sessions[tool.name] = session
            TOOL_SCHEMAS.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.input_schema,
                    },
                }
            )
        print(f" [mcp] connected '{name}': {[t.name for t in tools]}")

async def call_tool(name: str, args: dict) -> str:
    """Run a tool - ours directly, or an MCP servers over the protocol"""
    if name in TOOLS:
        return TOOLS[name](**args)
    if name not in mcp_sessions:
        return f"error: unknown tool {name}"
    result = await mcp_sessions[name].call_tool(name, args)
    return "\n".join(c.text for c in result.content if hasattr(c, "text"))

# agent loop
async def run_agent(user_message: str) -> str:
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
        response = await client.chat.completions.create(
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
            try:
                result = await call_tool(call.function.name, args)
            except TypeError as exc:
                result = f"error: invalid arguments for {call.function.name}: {exc}"

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": str(result),
                }
            )


async def main():
    async with AsyncExitStack() as stack:
        await connect_mcp(stack)
        print(f"\nv3 assistant ({MODEL}) with {len(TOOL_SCHEMAS)} tools - ctrl+c to quit")
        try:
            while True:
                question = await asyncio.to_thread(input, "\nyou:")
                print("\n assistant:", await run_agent(question))
        except (EOFError, KeyboardInterrupt):
            print("\nbye!")

if __name__ == "__main__":
    asyncio.run(main())