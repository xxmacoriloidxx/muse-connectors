#!/usr/bin/env python3
"""Call OpenRouter chat completions once, with the stored credential via surrogate.
Usage: openrouter_call.py <model> <prompt_file> [max_tokens]
Reads prompt from a file (keeps the prompt out of argv/logs), prints JSON response.
Guardrails (enforced by caller, documented in CONNECTOR.md): non-confidential text only,
one guarded call per run, no billing beyond free models unless the user approved credits.
"""
import json, sys, urllib.request, urllib.error
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")

def main():
    model = sys.argv[1]
    with open(sys.argv[2], encoding="utf-8") as f:
        prompt = f.read()
    max_tokens = int(sys.argv[3]) if len(sys.argv) > 3 else 800
    effort = sys.argv[4] if len(sys.argv) > 4 else "low"
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "reasoning": {"effort": effort},
        "include_reasoning": False,
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=body, method="POST",
        headers={"Content-Type": "application/json", "X-Title": "Yuni Ember trial"},
    )
    add_surrogate_to_request(request, "custom.openrouter", allowed_hosts=["openrouter.ai"])
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=240) as response:
            print(json.dumps(read_json_response(response), ensure_ascii=False, indent=2))
    except urllib.error.HTTPError as e:
        print(json.dumps({"http_error": e.code, "body": e.read().decode("utf-8", "replace")}, ensure_ascii=False, indent=2))
        sys.exit(2)

if __name__ == "__main__":
    main()
