"""Minimal client for a local Ollama server. The address is fixed to loopback."""
import json
import urllib.request

URL = "http://127.0.0.1:11434"
MODEL = "gemma3:4b"


def ask_json(prompt, schema, max_tokens=300, timeout=180):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "format": schema,
        "stream": False,
        "options": {"temperature": 0, "seed": 7, "num_predict": max_tokens, "num_ctx": 8192},
    }
    request = urllib.request.Request(
        f"{URL}/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(json.load(response)["message"]["content"])


def available():
    try:
        with urllib.request.urlopen(f"{URL}/api/tags", timeout=2) as response:
            return any(m["name"] == MODEL for m in json.load(response)["models"])
    except (OSError, ValueError, KeyError):
        return False
