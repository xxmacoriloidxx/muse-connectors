#!/usr/bin/env python3
"""Groq API helper for the custom.groq connector.

Guardrails (mirroring the custom.gemini / custom.openai agreements):
- One call per invocation. No automatic retries and no loops.
- The prompt is read from stdin so it does not sit in command arguments.
- No prompt or response is written to any file or log by this helper.
  Callers save pair files and log entries themselves, per the full-text
  record rule for external AI calls.
- Only text the user explicitly designates per occasion is sent. No
  automatic inclusion of memory or conversation context.
- Output cap defaults to 20000 tokens, the agreed runaway threshold.
  Reasoning models spend the budget on thought tokens first, so a
  small cap can return an empty body.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

BASE = "https://api.groq.com/openai/v1"
HOSTS = ["api.groq.com"]
CREDENTIAL = "custom.groq"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def call(method, path, body=None, timeout=120):
    data = None
    # A descriptive User-Agent is required. The urllib default UA is
    # refused at the Groq edge with Cloudflare error 1010 (verified
    # 2026-12-07 on the first list-models call).
    headers = {"User-Agent": "muse-custom-groq/1.0"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    add_surrogate_to_request(request, CREDENTIAL, allowed_hosts=HOSTS)
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, read_json_response(response)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw)
            err = payload.get("error", {})
            message = err.get("message", raw[:500])
            status_name = err.get("type", "") + "/" + err.get("code", "")
        except json.JSONDecodeError:
            message, status_name = raw[:500], ""
        return exc.code, {"error": {"message": message, "status": status_name}}


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list-models")
    ask = sub.add_parser("ask")
    ask.add_argument("--model", required=True)
    ask.add_argument("--max-output", type=int, default=20000)
    args = parser.parse_args()

    if args.cmd == "list-models":
        status, payload = call("GET", "/models", timeout=60)
        if status == 200:
            ids = sorted(m.get("id", "") for m in payload.get("data", []))
            print(json.dumps({"status": status, "count": len(ids), "models": ids}, ensure_ascii=False, indent=2))
        else:
            print(json.dumps({"status": status, **payload}, ensure_ascii=False, indent=2))
        return

    if args.cmd == "ask":
        prompt = sys.stdin.read()
        body = {
            "model": args.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": args.max_output,
        }
        status, payload = call("POST", "/chat/completions", body=body, timeout=300)
        print(json.dumps({"status": status, **payload}, ensure_ascii=False, indent=2))
        return


if __name__ == "__main__":
    main()
