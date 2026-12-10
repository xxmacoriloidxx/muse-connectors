# Mapbox

- `custom.mapbox` connects Muse to the Mapbox REST API. It authenticates with the registered `api_key` credential, placed as the `access_token` query parameter, and calls only `api.mapbox.com`.

- Helpers live in `~/workspace/custom-connectors/custom.mapbox/bin/`. `static_map.py` fetches a rendered map image from the Static Images API and saves it to a file.

## Connect

- The connection was registered with `credentials.request_api_access` and these details. Reuse them to reconnect:

```json
{
  "provider": "mapbox",
  "auth_scheme": "api_key",
  "placement": "query_param:access_token",
  "api_hosts": ["api.mapbox.com"]
}
```

- Before the first change in a conversation, prove access with a harmless read. Fetch the style definition as in the read operation below and check it returns 200.

## Credentials

- The registered connection holds the credential. Helpers import `/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py`, which returns an `hsurr:` surrogate and places it where the provider reads the key. Muse swaps in the real credential only on an approved request to a registered host.

- Never put a key, token, password or cookie in this doc, a helper, a command argument, an environment variable or a log. Never ask the user to paste one in chat.

- Keep redirects disabled on authenticated requests.

- On a 401 or 403, check the request first. Confirm that the helper attached the credential, that the host is registered and that the placement and scopes match.

- Only when a request that carried the credential is still rejected, call `credentials.request_api_access` with the details above and `"reconnect": true`.

## Read style definitions, TileJSON and geocoding results

- These reads are verified working with the stored credential. Each returns 200 with the credential attached through `url_with_surrogate_query_param`:

```text
GET https://api.mapbox.com/styles/v1/mapbox/streets-v12
GET https://api.mapbox.com/v4/mapbox.mapbox-streets-v8.json
GET https://api.mapbox.com/geocoding/v5/mapbox.places/Tokyo.json
```

- Build the authenticated URL with `url_with_surrogate_query_param(url, "custom.mapbox", allowed_hosts=["api.mapbox.com"])` and never print the resulting URL.

## Fetch a static map image

- This operation is written but not yet verified end to end, because the stored token currently refuses the rendering endpoints described under Recover from errors:

```text
python3 ~/workspace/custom-connectors/custom.mapbox/bin/static_map.py --overlay 'pin-s-a+e8871e(139.813929,35.696075)' --center 139.813929,35.696075 --zoom 16 --size 900x1200 --retina --out /path/to/map.jpg
```

- The overlay uses Static Images pin syntax `pin-s-{label}+{hex color}({lon},{lat})` joined by commas. A pin label is one letter or digit, or a Maki icon name such as `rail`. Width and height each cap at 1280 and `--retina` appends `@2x`.

## Recover from errors

- A 403 or 404 from the rendering endpoints (`/styles/v1/{user}/{style}/static/...`, `/tiles/...` and `/tile.json`) while the reads above return 200 means the stored token carries restrictions that exclude map rendering. The first stored token returned 403 and the second returned 404 on the same endpoints, and both read the style definition fine.

- To recover, ask the user to edit that same token in the Mapbox account console and remove its API restrictions and URL restrictions, which keeps the token value unchanged and needs no new setup here. Replacing it with the account Default public token through a reconnect also works.

- After a failed or timed-out change, check the current state with a read before trying again, because the first request may have completed.

## Limits

- Rendering endpoints stay unusable until the stored token is unrestricted. No other Mapbox products have been tested through this connector.

## Related skills

- Use `muse.skill_search` to find other skills and `muse.connector_search` to find other connectors.
