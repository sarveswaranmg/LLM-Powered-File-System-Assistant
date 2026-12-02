"""
LLM-powered resume file assistant using OpenAI function/tool calling.

Run:
    python llm_file_assistant.py
    python llm_file_assistant.py --query "Find resumes mentioning Python"

Set OPENAI_API_KEY in your environment or .env file.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from fs_tools import read_file, list_files, write_file, search_in_file

load_dotenv()
ROOT = Path(__file__).resolve().parent
DEFAULT_RESUME_DIR = ROOT / "sample_data" / "resumes"

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read and extract text from a PDF, DOCX, or TXT resume.",
            "parameters": {"type": "object", "properties": {
                "filepath": {"type": "string", "description": "Path to the file"}
            }, "required": ["filepath"], "additionalProperties": False}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files in a directory, optionally filtered by extension such as .pdf.",
            "parameters": {"type": "object", "properties": {
                "directory": {"type": "string"},
                "extension": {"type": ["string", "null"]}
            }, "required": ["directory"], "additionalProperties": False}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write text content to a file, creating parent directories.",
            "parameters": {"type": "object", "properties": {
                "filepath": {"type": "string"},
                "content": {"type": "string"}
            }, "required": ["filepath", "content"], "additionalProperties": False}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_in_file",
            "description": "Search a PDF, DOCX, or TXT file for a keyword and return context snippets.",
            "parameters": {"type": "object", "properties": {
                "filepath": {"type": "string"},
                "keyword": {"type": "string"}
            }, "required": ["filepath", "keyword"], "additionalProperties": False}
        }
    },
]

def _resolve_resume_path(filepath: str) -> str:
    """Resolve a bare resume filename inside the bundled resumes directory."""
    candidate = Path(filepath).expanduser()
    if candidate.exists():
        return str(candidate.resolve())
    if not candidate.is_absolute():
        in_resumes = DEFAULT_RESUME_DIR / candidate
        if in_resumes.exists():
            return str(in_resumes.resolve())
    return str(candidate)


def tool_read_file(filepath: str):
    resolved = _resolve_resume_path(filepath)
    print(f"[tool] read_file(filepath={resolved!r})", file=sys.stderr)
    return read_file(resolved)


def tool_search_in_file(filepath: str, keyword: str):
    resolved = _resolve_resume_path(filepath)
    print(
        f"[tool] search_in_file(filepath={resolved!r}, keyword={keyword!r})",
        file=sys.stderr,
    )
    return search_in_file(resolved, keyword)


def tool_write_file(filepath: str, content: str):
    # Keep generated summaries inside the project's outputs directory.
    candidate = Path(filepath).expanduser()
    if not candidate.is_absolute():
        if candidate.parts and candidate.parts[0] == "outputs":
            candidate = ROOT / candidate
        else:
            candidate = ROOT / "outputs" / candidate.name
    print(f"[tool] write_file(filepath={str(candidate)!r})", file=sys.stderr)
    return write_file(str(candidate), content)


FUNCTIONS = {
    "read_file": tool_read_file,
    "list_files": list_files,
    "write_file": tool_write_file,
    "search_in_file": tool_search_in_file,
}


def run_assistant(query: str, model: str = "command-a-03-2025") -> str:
    """Run a tool-calling conversation and return the assistant's final answer."""
    if not os.getenv("COHERE_API_KEY"):
        raise RuntimeError("COHERE_API_KEY is missing. Add your Cohere API key to .env.")
    # Cohere's OpenAI-compatible endpoint supports the same tool schema used below.
    client = OpenAI(
        api_key=os.getenv("COHERE_API_KEY"),
        base_url="https://api.cohere.ai/compatibility/v1",
    )
    system = f"""You are a careful resume-file assistant.
Use the provided tools for all file access; do not claim to have read files unless a tool returned them.
The default resume directory is: {DEFAULT_RESUME_DIR}
When the user says 'the resumes folder' without specifying a path, use that directory.
Use absolute paths for files in that directory. Never overwrite a source resume.
If the user gives only a resume filename (for example, resume_john_doe.pdf),
look for it inside this exact directory: {DEFAULT_RESUME_DIR}.
For summary requests:
1. Call read_file with the resume filename.
2. Use the returned resume content to write a concise factual summary.
3. Call write_file with a filename such as "resume_john_doe_summary.txt".
The application will save relative output filenames inside: {ROOT / "outputs"}.
Never write the summary into the source resume.
Do not invent candidate skills or experience. Mention when information is absent."""
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": query},
    ]

    # A bounded loop prevents accidental infinite tool-call cycles.
    for _ in range(8):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0.2,
        )
        message = response.choices[0].message
        if not message.tool_calls:
            print("[llm] Model returned a normal response (no tool calls).", file=sys.stderr)
            return message.content or "No response returned."
        print(f"[llm] Model requested {len(message.tool_calls)} tool call(s).", file=sys.stderr)
        messages.append(message.model_dump(exclude_none=True))
        for tool_call in message.tool_calls:
            name = tool_call.function.name
            try:
                args = json.loads(tool_call.function.arguments)
                if name not in FUNCTIONS:
                    output = {"success": False, "error": f"Unknown tool: {name}"}
                else:
                    print(f"[tool] Executing {name} with {args}", file=sys.stderr)
                output = FUNCTIONS[name](**args)
                print(f"[tool] Result: {output}", file=sys.stderr)
            except Exception as exc:
                print(f"[tool] ERROR in {name}: {type(exc).__name__}: {exc}", file=sys.stderr)
                output = {"success": False, "error": f"{type(exc).__name__}: {exc}"}
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(output, ensure_ascii=False),
            })
    return "Stopped after the maximum number of tool-call rounds. Please narrow the request."


def main():
    parser = argparse.ArgumentParser(description="LLM Resume File Assistant")
    parser.add_argument("--query", help="Single question to run; omit for interactive mode.")
    parser.add_argument("--model", default=os.getenv("COHERE_MODEL", "command-a-03-2025"))
    args = parser.parse_args()
    if args.query:
        print(run_assistant(args.query, args.model))
        return
    print("Resume File Assistant (type 'exit' to quit)")
    while True:
        try:
            query = input("\nYou: ").strip()
            if query.lower() in {"exit", "quit"}:
                break
            if query:
                print("\nAssistant:", run_assistant(query, args.model))
        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as exc:
            print(f"\nError: {exc}")


if __name__ == "__main__":
    main()
