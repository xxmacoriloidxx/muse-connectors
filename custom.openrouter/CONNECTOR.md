# OpenRouter

- `custom.openrouter` connects Muse to OpenRouter, a unified API gateway that routes one OpenAI compatible request to many model providers. It authenticates with the registered `api_key` credential and calls only `openrouter.ai`.

- The helper is `~/workspace/custom-connectors/custom.openrouter/bin/openrouter_call.py`. It sends one chat completion and prints the JSON response.

- Follow the external AI guardrails on every call. Send only non-confidential text the user designated for the call, make one guarded call per run, and do not connect paid billing. Free models carry the `:free` suffix in their model ID.

- Record every call, success or failure, as a pair file with a metadata header plus the full prompt and the full response or error under `~/workspace/goals/ai-3/files/openrouter-calls/`. Number files OR-001, OR-002 and so on.

## Connect

- The connection was registered with `credentials.request_api_access` and these details. Reuse them to reconnect:

```json
{
  "provider": "openrouter",
  "auth_scheme": "api_key",
  "placement": "bearer_header",
  "api_hosts": ["openrouter.ai"]
}
```

- Prove access with a harmless read of the key metadata endpoint `GET https://openrouter.ai/api/v1/key` before the first generation call in a new setup. A verified key returns `is_free_tier` and `usage` fields.

## Credentials

- The registered connection holds the credential. Helpers import `/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py`, which returns an `hsurr:` surrogate and places it where the provider reads the key. Muse swaps in the real credential only on an approved request to a registered host.

- Never put a key, token, password or cookie in this doc, a helper, a command argument, an environment variable or a log. Never ask the user to paste one in chat.

- Keep redirects disabled on authenticated requests.

- On a 401 or 403, check the request first. Confirm that the helper attached the credential, that the host is registered and that the placement and scopes match.

- Only when a request that carried the credential is still rejected, call `credentials.request_api_access` with the details above and `"reconnect": true`.

## Chat completion

- Send one guarded generation call with the helper. Write the prompt to a file first so it stays out of argv and logs:

```text
python3 ~/workspace/custom-connectors/custom.openrouter/bin/openrouter_call.py <model-id> <prompt-file> [max_tokens] [reasoning_effort]
```

- Read the answer from `choices[0].message.content` and the spend from `usage`. A free model call shows `usage.cost` of 0.

- Give reasoning models a generous `max_tokens`. Muse Ember 1.1 has mandatory reasoning and spends hundreds of tokens on it even at low effort, so a small cap returns `finish_reason: length` with empty content.

- Expect slow first calls. The surrogate proxy added about 55 seconds to a key read and the first generation attempt timed out at 120 seconds during connection, while later calls finished in about 17 to 32 seconds.

## Decisions models

- Some free models are decisions models, not chat models. Calling them through chat completions returns HTTP 400 with a message saying to use the `/api/alpha/decisions` endpoint instead.

- Verified decisions models on 2026-12-10 in call records OR-015 to OR-020 are the four Perplexity Decider variants, `antdigital/lingdt-decision-fast-1.0:free` and `respan/span-01-lite:free`.

- The decisions endpoint is verified working with the helper `~/workspace/custom-connectors/custom.openrouter/bin/openrouter_decisions.py`. Send a JSON file holding `state` and `questions`, where each question has a `type` of `choice`, `noul` or `score`, plus `instructions` and, for choice, a `criteria` object that maps each option to a description.

- In call records OR-030 to OR-032, Perplexity Decider V1.3, Decider Flash V1.3 and LingDT Decision Fast each classified all six hard test messages correctly in about one second per call, returning a probability per option. LingDT returned probabilities of almost exactly 0 or 1, so treat its confidence as coarse.

- Respan Span-01 Lite could not be called through this gateway. Its adapter demands `criteria` as a plain string while the gateway schema demands an object, as recorded in OR-035.

- A batch comparison of 13 chat models on 2026-12-10 lives in `~/workspace/goals/ai-3/files/openrouter-calls/batch-20261210/`. Every model that answered scored perfectly on the synthetic classification, extraction and arithmetic test, so speed and stability were the real differences.

## Verified models

- `meta/muse-ember-1.1:free` is verified working as of 2026-12-10 in call record OR-001. It classified six synthetic messages with no errors, extracted one record as exact JSON and computed two arithmetic items correctly, at a cost of $0.

- Treat Muse Ember 1.1 as a lightweight execution model only. Artificial Analysis measured a 24.2 percent hallucination rate, so verify its factual output before using it.

## Recover from errors

- A timeout before any response means the call may not have reached the model. Check key access with the harmless read, then retry once with a larger timeout and a larger `max_tokens`.

- A response with `finish_reason: length` and empty content means reasoning consumed the token cap. Raise `max_tokens` and lower the reasoning effort, then retry once.

- After a 429, stop calls to OpenRouter for that attempt and report the limit, following the service limit rules.

## Limits

- This connector cannot create an OpenRouter account or an API key. The user registers and issues the key, then enters it through the secure setup page.

- Free tier models are rate limited by OpenRouter and by the upstream provider. Availability and speed vary and neither is guaranteed.

- Paid models spend the user OpenRouter credits. Do not call a paid model without the user approving credits for that call.

## Related skills

- Use `muse.skill_search` to find other skills and `muse.connector_search` to find other connectors.
