#!/usr/bin/env python3
"""Call OpenRouter Decisions API once. Usage: openrouter_decisions.py <model> <request_json_file>
Prints JSON response. Non-confidential text only, one guarded call per run."""
import json, sys, urllib.request, urllib.error
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args): raise RuntimeError("redirect refused")
def main():
    with open(sys.argv[2], encoding="utf-8") as f: payload = json.load(f)
    payload["model"] = sys.argv[1]
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request("https://openrouter.ai/api/alpha/decisions", data=body, method="POST",
        headers={"Content-Type": "application/json", "X-Title": "Yuni decisions trial"})
    add_surrogate_to_request(req, "custom.openrouter", allowed_hosts=["openrouter.ai"])
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=180) as r:
            print(json.dumps(read_json_response(r), ensure_ascii=False, indent=2))
    except urllib.error.HTTPError as e:
        print(json.dumps({"http_error": e.code, "body": e.read().decode("utf-8","replace")}, ensure_ascii=False, indent=2)); sys.exit(2)
if __name__ == "__main__": main()
