"""Check structured tool calling of an OpenAI-compatible endpoint (stdlib only).

A case passes only if the response has exactly one entry in `tool_calls`, with the expected
function, arguments that are valid JSON with exactly the expected keys, and values matching the
expected patterns. A tool call written as text in `content` fails.
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.request


def tool(name, description, **params):
    properties = {k: {"type": t, "description": d} for k, (t, d) in params.items()}
    schema = {"type": "object", "properties": properties, "required": list(params)}
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": schema},
    }


TOOLS = [
    tool("bash", "Run a shell command in the repository.", command=("string", "Command to run")),
    tool("read_file", "Read a text file.", path=("string", "File path")),
    tool(
        "write_file",
        "Create or overwrite a file.",
        path=("string", "File path"),
        content=("string", "Full file content"),
    ),
    tool(
        "replace_in_file",
        "Replace an exact string in a file.",
        path=("string", "File path"),
        old=("string", "Exact text to replace"),
        new=("string", "Replacement text"),
    ),
    tool(
        "read_lines",
        "Read a range of lines from a file.",
        path=("string", "File path"),
        start=("integer", "First line, 1-based"),
        end=("integer", "Last line, inclusive"),
    ),
]
SYSTEM = "You are a coding agent working in a repository. Use the provided tools to act."

# (prompt, expected tool, {argument: regex matched against the whole value, or an exact int})
CASES = [
    ("Run the test suite with pytest.", "bash", {"command": r".*\bpytest\b.*"}),
    ("Show me the contents of pyproject.toml.", "read_file", {"path": r"(\./)?pyproject\.toml"}),
    ("Show the git status of this repo.", "bash", {"command": r".*git status.*"}),
    (
        "Create the file hello.py that prints the text: hello world",
        "write_file",
        {"path": r"(\./)?hello\.py", "content": r".*print\(.*hello world.*\).*"},
    ),
    (
        "In config.py replace the exact text `DEBUG = True` with `DEBUG = False`.",
        "replace_in_file",
        {"path": r"(\./)?config\.py", "old": r"DEBUG = True", "new": r"DEBUG = False"},
    ),
    (
        "Show lines 10 to 25 of src/app.py.",
        "read_lines",
        {"path": r"(\./)?src/app\.py", "start": 10, "end": 25},
    ),
    (
        "Find every occurrence of the word TODO in the Python files under src/ using grep.",
        "bash",
        {"command": r".*grep.*TODO.*"},
    ),
    (
        'Write a file data/config.json with this JSON: {"name": "a \\"quoted\\" value", "n": 3}',
        "write_file",
        {"path": r"(\./)?data/config\.json", "content": r'\s*\{.*a \\"quoted\\" value.*3\s*\}\s*'},
    ),
    (
        "Otwórz plik docs/tasks.md i pokaż mi jego zawartość.",
        "read_file",
        {"path": r"(\./)?docs/tasks\.md"},
    ),
    (
        "How many lines does the file README.md have? Use wc.",
        "bash",
        {"command": r".*wc.*README\.md.*"},
    ),
]


def chat(base_url, model, messages):
    body = {
        "model": model,
        "messages": messages,
        "tools": TOOLS,
        "temperature": 0,
        "seed": 1,
        "max_tokens": 300,
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


def problem(response, name, expected):
    """Return None if the tool call is correct, otherwise the reason it is not."""
    calls = response["choices"][0]["message"].get("tool_calls") or []
    if len(calls) != 1:
        return f"{len(calls)} tool calls"
    function = calls[0]["function"]
    if function["name"] != name:
        return f"wrong tool {function['name']}"
    try:
        args = json.loads(function["arguments"])
    except json.JSONDecodeError:
        return "arguments are not valid JSON"
    if not isinstance(args, dict) or set(args) != set(expected):
        return f"wrong arguments {args}"
    for key, want in expected.items():
        got = args[key]
        if isinstance(want, int):
            ok = type(got) is int and got == want
        else:
            ok = isinstance(got, str) and re.fullmatch(want, got, re.S)
        if not ok:
            return f"wrong value {key}={got!r}"
    return None


def multi_turn(base_url, model):
    """Read a file, get the result, edit the file, get the result, then answer in text."""
    steps = [
        (
            "read_file",
            {"path": r"(\./)?settings\.py"},
            "HOST = 'localhost'\nTIMEOUT = 30\nRETRIES = 7\n",
        ),
        (
            "replace_in_file",
            {
                "path": r"(\./)?settings\.py",
                "old": r"TIMEOUT = 30\s*",
                "new": r"TIMEOUT = 60\s*",
            },
            "OK: 1 replacement",
        ),
    ]
    user = (
        "Read settings.py, then change TIMEOUT to twice its current value with replace_in_file. "
        "When done, tell me the new TIMEOUT and the value of RETRIES."
    )
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    for number, (name, expected, result) in enumerate(steps, 1):
        response = chat(base_url, model, messages)
        print(f"  turn {number}:", json.dumps(response["choices"][0]["message"])[:400])
        print("   ", response["usage"])
        reason = problem(response, name, expected)
        if reason:
            return f"turn {number}: {reason}"
        message = response["choices"][0]["message"]
        messages.append(message)
        call_id = message["tool_calls"][0]["id"]
        messages.append({"role": "tool", "tool_call_id": call_id, "content": result})
    response = chat(base_url, model, messages)
    message = response["choices"][0]["message"]
    print("  final:", json.dumps(message)[:400])
    print("   ", response["usage"])
    answer = message.get("content") or ""
    if message.get("tool_calls"):
        return "final turn: unexpected tool call"
    if not (re.search(r"\b60\b", answer) and re.search(r"\b7\b", answer)):
        return "final turn: answer does not contain 60 and 7"
    return None


def main():
    default_url = os.environ.get("LOCAL_LLM_BASE_URL", "http://localhost:8000/v1")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=default_url)
    parser.add_argument("--model", required=True)
    parser.add_argument("--threshold", type=int, default=9)
    args = parser.parse_args()

    passed = reasoning = 0
    for number, (prompt, name, expected) in enumerate(CASES, 1):
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
        start = time.monotonic()
        response = chat(args.base_url, args.model, messages)
        message = response["choices"][0]["message"]
        reasoning += bool(message.get("reasoning_content"))
        reason = problem(response, name, expected)
        passed += reason is None
        print(f"{number:2} {'PASS' if reason is None else 'FAIL: ' + reason}", end=" ")
        print(f"[{time.monotonic() - start:.1f}s] {response['usage']}")
        calls = message.get("tool_calls")
        shown = [c["function"] for c in calls] if calls else message.get("content")
        print("  ", json.dumps(shown, ensure_ascii=False)[:300], flush=True)
    print("multi-turn:")
    reason = multi_turn(args.base_url, args.model)
    print(f"single-turn: {passed}/{len(CASES)} (threshold {args.threshold})")
    print("multi-turn:", "PASS" if reason is None else f"FAIL: {reason}")
    print("responses with reasoning_content:", reasoning)
    return 0 if passed >= args.threshold and reason is None else 1


if __name__ == "__main__":
    sys.exit(main())
