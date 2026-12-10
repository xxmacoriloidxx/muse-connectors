#!/usr/bin/env python3
"""Gemini API helper for the custom.gemini connector.

Guardrails (agreed with the user on 2026-11-18, limits revised 2026-11-19):
- One call per invocation. No automatic retries and no loops.
- Thinking level defaults to high (set by the user on 2026-11-19; low has
  basically no use case beyond trivial connectivity tests). When the
  thinking level is high or xhigh and no numeric cap is given, the call
  is automatically uncapped (the user's standing rule).
- The prompt is read from stdin so it does not sit in command arguments.
- No prompt or response is written to any file or log by this helper.
- Output cap defaults to 20000 tokens (thinking tokens share this
  budget, so the old 1024 default truncated thinking-model answers;
  revised 8192 -> 20000 by the user on 2026-11-21: 20000 tokens / 10
  minutes is the runaway threshold, anything beyond that should use
  --unlimited deliberately). The numeric cap stays within 1..20000.
  Standing rule (user, 2026-11-19): when the
  user designates thinking level high or xhigh, always pass --unlimited;
  for other levels, only when the user explicitly instructs it for that
  task. With --unlimited, maxOutputTokens is omitted entirely and the
  model's own limit applies.
- The ask timeout is 600 seconds (10 minutes, set by the user on
  2026-11-19 after a high-thinking call timed out at 120 seconds).
- The decide subcommand calls the Decisions API (Gemini Decision 1),
  which generates no text and returns calibrated probabilities for
  closed-set questions (noul / choice / score). Same guardrails: one
  call per invocation, request JSON from stdin, nothing logged by the
  helper, non-confidential text only. The user asked on 2026-11-19 for
  it to be used actively for simple everyday classification tasks.
- The embed subcommand calls embedContent (Gemini Embedding 1) and
  turns one text from stdin into a vector. It prints only a summary
  (dimension count and a short preview); the full vector is written
  only when --out names a file. Same guardrails as decide.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

BASE = "https://generativelanguage.googleapis.com"
HOSTS = ["generativelanguage.googleapis.com"]
CREDENTIAL = "custom.gemini"
DEFAULT_MODEL = "gemini-4-hydrogen"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def call(method, url, body=None, timeout=60):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    add_surrogate_to_request(request, CREDENTIAL, allowed_hosts=HOSTS)
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, read_json_response(response)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw)
            message = payload.get("error", {}).get("message", raw[:500])
            status_name = payload.get("error", {}).get("status", "")
        except json.JSONDecodeError:
            message, status_name = raw[:500], ""
        return exc.code, {"error": {"message": message, "status": status_name}}


def cmd_list_models(args):
    status, payload = call("GET", f"{BASE}/v1beta/models", timeout=120)
    if status != 200:
        print(json.dumps({"http_status": status, "error": payload.get("error")}, ensure_ascii=False))
        return 1
    models = []
    for model in payload.get("models", []):
        methods = model.get("supportedGenerationMethods", [])
        if "generateContent" in methods:
            models.append(model.get("name", "").removeprefix("models/"))
    print(json.dumps({
        "http_status": status,
        "generate_content_models": models,
        "hydrogen_available": DEFAULT_MODEL in models,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_ask(args):
    prompt = sys.stdin.read().strip()
    if not prompt:
        print("error: empty prompt on stdin", file=sys.stderr)
        return 2
    if len(prompt) > 100000:
        print("error: prompt too long for a single guarded call", file=sys.stderr)
        return 2
    generation_config = {"thinkingConfig": {"thinkingLevel": args.thinking}}
    if not args.unlimited:
        generation_config["maxOutputTokens"] = args.max_output_tokens
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }
    url = f"{BASE}/v1beta/models/{args.model}:generateContent"
    status, payload = call("POST", url, body=body, timeout=600)
    if status != 200:
        print(json.dumps({"http_status": status, "error": payload.get("error")}, ensure_ascii=False))
        return 1
    texts = []
    for candidate in payload.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            if "text" in part and not part.get("thought"):
                texts.append(part["text"])
    usage = payload.get("usageMetadata", {})
    print(json.dumps({
        "http_status": status,
        "model": args.model,
        "thinking_level": args.thinking,
        "max_output_tokens": "unlimited" if args.unlimited else args.max_output_tokens,
        "text": "\n".join(texts),
        "usage": {
            "prompt_tokens": usage.get("promptTokenCount"),
            "output_tokens": usage.get("candidatesTokenCount"),
            "thought_tokens": usage.get("thoughtsTokenCount"),
            "total_tokens": usage.get("totalTokenCount"),
        },
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_decide(args):
    raw = sys.stdin.read().strip()
    if not raw:
        print("error: empty request JSON on stdin", file=sys.stderr)
        return 2
    try:
        request_body = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"error: request is not valid JSON: {exc}", file=sys.stderr)
        return 2
    if not isinstance(request_body, dict) or "input" not in request_body:
        print("error: request JSON needs an 'input' field", file=sys.stderr)
        return 2
    questions = request_body.get("questions")
    if not isinstance(questions, dict) or not questions:
        print("error: request JSON needs a non-empty 'questions' object", file=sys.stderr)
        return 2
    if len(questions) > 1000:
        print("error: at most 1000 questions per call", file=sys.stderr)
        return 2
    body = {"model": args.model, "input": request_body["input"], "questions": questions}
    status, payload = call("POST", f"{BASE}/v1beta/decisions", body=body, timeout=120)
    if status != 200:
        print(json.dumps({"http_status": status, "error": payload.get("error")}, ensure_ascii=False))
        return 1
    print(json.dumps({
        "http_status": status,
        "model": args.model,
        "answers": payload.get("answers", {}),
        "usage": payload.get("usage", {}),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_embed(args):
    text = sys.stdin.read().strip()
    if not text:
        print("error: empty text on stdin", file=sys.stderr)
        return 2
    if len(text) > 100000:
        print("error: text too long for a single guarded call", file=sys.stderr)
        return 2
    body = {"content": {"parts": [{"text": text}]}}
    if args.task_type:
        body["taskType"] = args.task_type
    url = f"{BASE}/v1beta/models/{args.model}:embedContent"
    status, payload = call("POST", url, body=body, timeout=120)
    if status != 200:
        print(json.dumps({"http_status": status, "error": payload.get("error")}, ensure_ascii=False))
        return 1
    values = payload.get("embedding", {}).get("values", [])
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump({"model": args.model, "dimensions": len(values), "values": values}, fh)
    print(json.dumps({
        "http_status": status,
        "model": args.model,
        "dimensions": len(values),
        "preview": [round(v, 4) for v in values[:5]],
        "written_to": args.out,
    }, ensure_ascii=False, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description="Gemini API helper")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list-models", help="List models that support generateContent")

    ask = sub.add_parser("ask", help="Send one prompt from stdin to a model")
    ask.add_argument("--model", default=DEFAULT_MODEL)
    ask.add_argument("--thinking", default="high", choices=["low", "medium", "high", "xhigh"])
    ask.add_argument("--max-output-tokens", type=int, default=None)
    ask.add_argument("--unlimited", action="store_true",
                     help="Omit maxOutputTokens entirely. Use only when the user "
                          "explicitly instructs an uncapped call for that task.")

    decide = sub.add_parser("decide", help="Send one Decisions API request JSON from stdin "
                                           "(Gemini Decision 1: probabilities, no generated text)")
    decide.add_argument("--model", default="gemini-decision-1")

    embed = sub.add_parser("embed", help="Embed one text from stdin (Gemini Embedding 1: "
                                         "prints a summary; full vector only with --out)")
    embed.add_argument("--model", default="gemini-embedding-001")
    embed.add_argument("--task-type", default=None,
                       help="Optional embedContent taskType, e.g. SEMANTIC_SIMILARITY")
    embed.add_argument("--out", default=None,
                       help="Write the full vector JSON to this file")

    args = parser.parse_args()
    if args.command == "list-models":
        return cmd_list_models(args)
    if args.command == "decide":
        return cmd_decide(args)
    if args.command == "embed":
        return cmd_embed(args)
    if args.command == "ask":
        if args.max_output_tokens is None:
            if args.thinking in ("high", "xhigh"):
                args.unlimited = True
            else:
                args.max_output_tokens = 20000
        if not args.unlimited and not (1 <= args.max_output_tokens <= 20000):
            print("error: --max-output-tokens must be between 1 and 20000 (or pass --unlimited)", file=sys.stderr)
            return 2
        return cmd_ask(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
