import sys
import json
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

from openai import OpenAI

client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
MODEL = "qwen3:8b"

WORKSPACE = Path(__file__).parent / "workspace"

# actual tools : plain python functions

def list_files()-> str:
    """List the files in the assistants workspace folder."""
    return "\n".join(p.name for p in WORKSPACE.iterdir()) or "(empty)"

def read_files(filename:str) ->str:
    """Read a file from the workspace folder"""
    path = WORKSPACE / filename
    if not path.is_file():
        return f"error: no file named {filename}"
    return path.read_text(encoding="utf-8")

TOOLS = {"list_files" : list_files, "read_files": read_files}

# what the model sees: a json description of each tool

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function" : {
            "name" : "list_files",
            "description" : "List the files in the users workspace folder",
            "parameters" : {"type":"object","properties":{}},
        },
    },
    {
        "type" : "function",
        "function" : {
            "name" : "read_files",
            "description" : "Read one file from the users workspace folder",
            "parameters":{
                "type" : "object",
                "properties" : {"filename":{"type":"string"}},
                "required":["filename"],
            },
        },
    },
]

def chat(user_message :str) -> str:
    messages = [
        {"role":"system","content":"You are a helpful personal assistant."},
        {"role":"user","content":user_message},
    ]

    response = client.chat.completions.create(
        model=MODEL, messages=messages, tools=TOOL_SCHEMAS
    )
    message = response.choices[0].message

    # the model didnt want a tool, just answer
    if not message.tool_calls:
        return message.content or ""

    # run the tool it asked for and give it the result
    messages.append(message)
    for call in message.tool_calls:
        args = json.loads(call.function.arguments or "{}")
        print(f"[tool] {call.function.name}({args})")
        result = TOOLS[call.function.name](**args)
        messages.append(
            {"role":"tool", "tool_call_id":call.id, "content":result}
        )

    final = client.chat.completions.create(model=MODEL, messages=messages)
    return final.choices[0].message.content

if __name__=="__main__":
    print(f"v1 assistant ({MODEL}) - ctrl+c to quit")
    try:
        while True:
            question = input("\nyou: ")
            print("\nassistant:", chat(question))
    except (EOFError, KeyboardInterrupt):
        print("\nbye!")