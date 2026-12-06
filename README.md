# Building an AI Agent Harness, One Piece at a Time

I wanted to understand what actually happens when an AI assistant does more than generate text.

How does it decide to use a tool? How does that tool get executed? How does an assistant remember something between conversations? And how can the same agent work with a local model today and a hosted model tomorrow?

Rather than relying entirely on an agent framework that abstracts these details away, I decided to build a small agent harness myself using Python.

I started with a basic chat interface and gradually added tool calling, workspace access, persistent memory, MCP integration, and support for different models.

This repository documents that journey.

## What does it do?

At its core, this is a command-line personal AI assistant.

It can:

- **Interact with different LLMs:** Connect to local Ollama models and configured hosted model endpoints through an OpenAI-compatible interface.
- **Use tools:** List files, read documents, write files, and save useful information through Python functions.
- **Connect to MCP servers:** Discover and use external tools exposed by configured Model Context Protocol servers.
- **Remember information:** Load persistent memory from a Markdown file and append new facts to it.
- **Maintain conversation context:** Keep the conversation history available while switching between models.

The goal wasn't to build another chatbot. I wanted to understand the machinery that allows a language model to interact with the world around it.

## How I built it

I deliberately kept the earlier versions in the repository. Each version explores a different part of the architecture.

| Version | What changed |
|---|---|
| `v0.py` | Started with a basic LLM chat loop using Ollama. |
| `v1.py` | Introduced function calling. The model could request local Python tools. |
| `v2.py` | Improved the tool loop with argument handling, error handling, and workspace path checks. |
| `v3.py` | Added asynchronous execution and MCP server integration. |
| `v4.py` | Introduced conversation history and persistent file-based memory. |
| `harness.py` | Brought the components together into a configurable agent harness. |

Keeping these iterations helped me understand why each component exists instead of treating the entire agent as a black box.

## How the agent works

The main logic lives in `harness.py`.

The agent follows a continuous tool-calling loop:

1. The user sends a message.
2. The harness sends the conversation history and available tool schemas to the selected LLM.
3. The model decides whether it can answer directly or needs a tool.
4. When a tool is requested, the harness identifies and executes it.
5. The result is added back to the conversation.
6. The model receives the result and continues reasoning until it produces a normal response.

An important distinction: the model does not execute Python functions or access the filesystem directly. It requests a tool call, while the harness handles execution and returns the result.

That separation is one of the main things I wanted to understand while building this.

## A little about MCP integration

I also wanted to experiment with the Model Context Protocol rather than limiting the assistant to functions written inside the project.

The harness reads `mcp_servers.json`, launches the configured servers through standard input/output, initializes MCP client sessions, and discovers the tools exposed by those servers.

Their input schemas are then added to the tool definitions available to the model.

This makes it possible to extend the assistant without hardcoding every external tool into the main agent loop.

## Memory

Memory is intentionally simple.

The assistant loads `memory.md` into its system prompt when it starts. When it learns something worth retaining, it can call `save_memory`, which appends that information to the Markdown file.

It is a small example of persistent, file-based memory—not a vector database or a sophisticated retrieval system.

I wanted to start with something I could inspect, understand, and modify easily.

## Model configuration

One thing I wanted to explore was model portability.

The harness uses the OpenAI Python SDK with configurable endpoints, so the same agent loop can be used with different OpenAI-compatible services.

The current model registry contains:

| Name | Configured model |
|---|---|
| `local` | Qwen3 8B through Ollama |
| `local-small` | Qwen3.5 2B through Ollama |
| `gpt` | GPT-5.2 through the configured OpenAI endpoint |
| `claude` | Claude Sonnet 5 through the configured Anthropic-compatible endpoint |

The model can be changed while the program is running.

## Project structure

```text
agent-harness-build/
│
├── harness.py
├── v0.py
├── v1.py
├── v2.py
├── v3.py
├── v4.py
│
├── mcp_servers.json
├── memory.md
│
├── workspace/
│   ├── combined.txt
│   ├── summary.txt
│   ├── test.txt
│   └── world.txt
│
├── pyproject.toml
└── uv.lock
```

## Getting started

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- [Ollama](https://ollama.com/)
- An MCP server executable for the servers you configure

### 1. Clone the repository

```bash
git clone https://github.com/revathikrishapk/agent-harness-build.git

cd agent-harness-build
```

### 2. Install dependencies

```bash
uv sync
```

### 3. Pull the default local model

```bash
ollama pull qwen3:8b
```

Make sure Ollama is running before launching the application.

### 4. Configure MCP servers

Check `mcp_servers.json` and make sure each entry points to the server you intend to use.

For example:

```json
{
  "mcpServers": {
    "time": {
      "command": "uvx",
      "args": ["mcp-server-time"]
    },
    "fetch": {
      "command": "uvx",
      "args": ["mcp-server-fetch"]
    }
  }
}
```

The checked-in configuration currently points both entries to the time server, so update the `fetch` entry when you want to use the fetch server.

### 5. Run the harness

```bash
uv run python harness.py
```

## Available commands

Once the assistant starts, you can use:

| Command | Description |
|---|---|
| `/models` | Display available models |
| `/model local` | Switch to the local Qwen model |
| `/model local-small` | Switch to the smaller local model |
| `/model gpt` | Switch to the configured OpenAI endpoint |
| `/model claude` | Switch to the configured Anthropic-compatible endpoint |
| `/tools` | Display available local and MCP tools |
| `/memory` | View saved memory |
| `/quit` | Exit the application |

For hosted models, configure the appropriate API keys as environment variables before running the harness.

**PowerShell**

```powershell
$env:OPENAI_API_KEY = "your-openai-api-key"
$env:ANTHROPIC_API_KEY = "your-anthropic-api-key"
```

**macOS / Linux**

```bash
export OPENAI_API_KEY="your-openai-api-key"
export ANTHROPIC_API_KEY="your-anthropic-api-key"
```

The configured model identifiers and endpoints may need to be adjusted to match the providers and accounts you use.

## Things I want to improve

This is a learning-focused implementation, and I don't want to present it as production-ready when there is still work to do.

Some areas I'd like to improve:

- Add stronger workspace path validation to the final harness before allowing file operations on untrusted input.
- Introduce a maximum number of tool-calling iterations.
- Improve tool argument validation and error reporting.
- Add better memory management, including updating and deleting saved facts.
- Handle duplicate tool names across different MCP servers.
- Add automated tests and structured logging.
- Improve configuration validation and recovery when an MCP server fails to start.

These are some of the next steps I'd like to explore as the project evolves.

## Why this project?

I built this because I wanted to understand agentic systems at a lower level.

Tool calling, orchestration, context management, memory, MCP, and model portability are all interesting on their own. Putting them together into a working system helped me understand how these pieces interact.

There is still a lot I can improve, but that is exactly why I wanted to build it myself.

**I would rather understand how an agent works under the hood than just know how to call an agent framework.**

---

**Built with:** Python · Ollama · OpenAI Python SDK · Pydantic · Model Context Protocol (MCP)
