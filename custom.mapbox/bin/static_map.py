#!/usr/bin/env python3
"""Fetch a Mapbox Static Images API map using the stored custom.mapbox credential.

Usage:
  static_map.py --overlay 'pin-s-a+e8871e(139.80,35.70),...' \
                --center 139.8086,35.7027 --zoom 16 \
                --size 900x1200 --out /path/to/map.jpg [--retina]

The access token is never handled directly: a surrogate is placed in the
access_token query parameter and the runtime swaps in the real credential
on approved egress to api.mapbox.com. The authenticated URL is never printed.
"""
import argparse
import sys
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import url_with_surrogate_query_param, read_response_body


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--overlay", required=True, help="Static Images overlay string (pins etc.)")
    ap.add_argument("--center", required=True, help="lon,lat")
    ap.add_argument("--zoom", required=True)
    ap.add_argument("--size", required=True, help="WxH, each <= 1280")
    ap.add_argument("--style", default="mapbox/streets-v12")
    ap.add_argument("--format", default="jpg", choices=["jpg", "png"])
    ap.add_argument("--retina", action="store_true")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    retina = "@2x" if args.retina else ""
    url = (
        f"https://api.mapbox.com/styles/v1/{args.style}/static/"
        f"{args.overlay}/{args.center},{args.zoom}/{args.size}{retina}.{args.format}"
    )
    auth_url = url_with_surrogate_query_param(
        url, "custom.mapbox", allowed_hosts=["api.mapbox.com"]
    )
    request = urllib.request.Request(auth_url, headers={"User-Agent": "muse-mapbox-connector/1.0"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=60) as response:
        body = read_response_body(response)
        ctype = response.headers.get_content_type()
    with open(args.out, "wb") as fh:
        fh.write(body)
    print(f"saved {args.out}: {len(body)} bytes, content-type {ctype}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
