"""Setup: .env values, API key, model, and the one LLM call. Nothing else reads env vars."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def load_env(path=ROOT / ".env"):
    """KEY=value lines; '#' starts a comment. Real env vars win over the file."""
    if not os.path.exists(path):
        return
    for line in open(path):
        line = line.split("#")[0].strip()
        if "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def config():
    load_env()
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.exit("Set GEMINI_API_KEY in .env (see .env.example).")
    return {"key": key, "model": os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL}


def call_llm(prompt, timeout=30, model=None, retries=3):
    """Send one prompt to Google AI Studio, return the model's text.
    Retries rate limits (429), overload (503) and timeouts with backoff; then fails loudly."""
    cfg = config()
    body = json.dumps({"model": model or cfg["model"], "input": prompt}).encode()
    headers = {"x-goog-api-key": cfg["key"], "Content-Type": "application/json"}
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(ENDPOINT, body, headers), timeout=timeout) as resp:
                reply = json.load(resp)
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 503) or attempt == retries:
                sys.exit(f"LLM provider returned {e.code}: {e.read().decode()[:300]}")
        except Exception as e:  # timeout / network
            if attempt == retries:
                sys.exit(f"LLM provider unreachable after {retries + 1} tries: {e}")
        time.sleep(2 ** (attempt + 1))  # 2s, 4s, 8s
    return next(c["text"] for s in reply["steps"] if s["type"] == "model_output"
                for c in s["content"] if c["type"] == "text")
