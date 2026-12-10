#!/usr/bin/env python3
"""MCP client CLI for Parallel (custom.parallel), keyless free mode.

Adapted from the custom-connector-setup MCP client template, with two
documented deviations:

1. Keyless by design (KEYLESS = True). Parallel's MCP server offers
   web_search / web_fetch / web_decisions for free with no account and
   no API key, at lower rate limits, so no credential is registered for
   custom.parallel and the surrogate step is skipped. If an API key is
   ever approved by the user, register it first, restore the
   add_surrogate_to_request call, and set KEYLESS = False in the same
   change. Never pass a key via config, arguments, or the environment.

2. Transport uses requests (urllib3) instead of urllib/http.client.
   Verified 2026-11-24: through this environment's proxy, http.client's
   strict chunked decoding fails on this server's larger SSE responses
   (IncompleteRead at varying offsets, e.g. 29,021 of ~40,000 bytes on
   tools/list), while curl and urllib3 read the same responses intact.
   Everything else follows the template: one session per invocation,
   no redirects, no retries, 45-second timeout, ALLOWED_TOOLS gating,
   and tool results treated as untrusted data.
"""

import argparse
import json
from pathlib import Path
import sys

import requests

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import DynamicCredentialError, add_surrogate_to_request


PROVIDER = "custom.parallel"
ENDPOINT = "https://mcp.parallel.ai/mcp"
KEYLESS = True
ALLOWED_TOOLS: set[str] = {"web_search", "web_fetch", "web_decisions"}
PROTOCOLS = {"2025-11-25", "2025-06-18", "2025-03-26"}


class McpError(RuntimeError):
    """A transport or protocol failure with no automatic replay."""


class Client:
    def __init__(self):
        import urllib.parse
        endpoint = urllib.parse.urlsplit(ENDPOINT)
        if (
            not PROVIDER.startswith("custom.")
            or endpoint.scheme != "https"
            or not endpoint.hostname
            or endpoint.username
            or endpoint.password
            or endpoint.query
            or endpoint.fragment
            or endpoint.port not in (None, 443)
        ):
            raise McpError("Configure a registered provider and its fixed HTTPS endpoint")
        self.host = endpoint.hostname
        self.session = requests.Session()
        self.mcp_session = None
        self.protocol = "2025-11-25"
        self.sequence = 0

    def send(self, method, params, *, notification=False):
        self.sequence += 1
        request_id = None if notification else self.sequence
        body = {"jsonrpc": "2.0", "method": method, "params": params}
        if request_id is not None:
            body["id"] = request_id
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": self.protocol,
        }
        if self.mcp_session:
            headers["Mcp-Session-Id"] = self.mcp_session
        try:
            response = self.session.post(
                ENDPOINT,
                data=json.dumps(body).encode(),
                headers=headers,
                timeout=45,
                allow_redirects=False,
            )
        except requests.RequestException:
            raise McpError("MCP request did not complete; check any write before retrying") from None
        if response.is_redirect or response.is_permanent_redirect:
            raise McpError("MCP endpoint redirected; verify the endpoint before continuing")
        if session := response.headers.get("Mcp-Session-Id"):
            if not all(33 <= ord(c) <= 126 for c in session):
                raise McpError("MCP server returned an invalid session header")
            self.mcp_session = session
        if notification:
            if response.status_code == 202:
                return None
            raise McpError("MCP server did not accept the initialization notification")
        if response.status_code != 200:
            raise McpError(f"MCP returned HTTP {response.status_code}; the operation was not replayed")
        return self.read_result(response, request_id)

    @staticmethod
    def decode(payload, request_id):
        message = json.loads(payload)
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            raise McpError("MCP returned an invalid JSON-RPC message")
        if type(message.get("id")) is not int or message["id"] != request_id:
            return None
        if "error" in message:
            raise McpError("MCP returned a JSON-RPC error; the operation was not replayed")
        if not isinstance(message.get("result"), dict):
            raise McpError("MCP returned no result object")
        return message["result"]

    @classmethod
    def read_result(cls, response, request_id):
        content_type = response.headers.get("Content-Type", "").split(";")[0].strip()
        if content_type == "application/json":
            result = cls.decode(response.content, request_id)
            if result is None:
                raise McpError("MCP returned the wrong request ID")
            return result
        if content_type != "text/event-stream":
            raise McpError("MCP returned an unsupported content type")
        text = response.content.replace(b"\r\n", b"\n").decode("utf-8", errors="replace")
        for block in text.split("\n\n"):
            data = [line[5:].lstrip() for line in block.split("\n")
                    if line.startswith("data:")]
            if data:
                result = cls.decode("\n".join(data).encode(), request_id)
                if result is not None:
                    return result
        raise McpError("MCP event stream ended before the matching result")

    def initialize(self):
        result = self.send("initialize", {
            "protocolVersion": self.protocol,
            "capabilities": {},
            "clientInfo": {"name": "muse-custom-connector", "version": "1"},
        })
        protocol = result.get("protocolVersion")
        capabilities = result.get("capabilities")
        if (
            not isinstance(protocol, str)
            or protocol not in PROTOCOLS
            or not isinstance(capabilities, dict)
            or not isinstance(capabilities.get("tools"), dict)
        ):
            raise McpError("MCP server did not negotiate a supported tool protocol")
        self.protocol = protocol
        self.send("notifications/initialized", {}, notification=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    listing = subparsers.add_parser("list-tools")
    listing.add_argument("--cursor")
    calling = subparsers.add_parser("call-tool")
    calling.add_argument("--name", required=True)
    calling.add_argument("--arguments-file", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "call-tool":
        if args.name not in ALLOWED_TOOLS:
            parser.error("Inspect this operation's schema and add its exact name to ALLOWED_TOOLS")
        arguments = json.loads(args.arguments_file.read_bytes())
        if not isinstance(arguments, dict):
            parser.error("arguments must be a JSON object")
    client = Client()
    client.initialize()
    if args.command == "list-tools":
        result = client.send("tools/list", {"cursor": args.cursor} if args.cursor else {})
    else:
        result = client.send("tools/call", {"name": args.name, "arguments": arguments})
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result.get("isError") else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (McpError, DynamicCredentialError, ValueError, OSError, requests.RequestException) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1)
