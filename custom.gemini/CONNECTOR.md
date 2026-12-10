# Gemini

- `custom.gemini` connects Muse to the Gemini Developer API over REST. It authenticates with the registered `api_key` credential and calls only `generativelanguage.googleapis.com`.

- The helper is `~/workspace/custom-connectors/custom.gemini/bin/gemini.py`. It lists models and sends one guarded text prompt per run.

## Connect

- The connection was registered with `credentials.request_api_access` and these details. Reuse them to reconnect:

```json
{
  "provider": "gemini",
  "auth_scheme": "api_key",
  "placement": "custom_header:x-goog-api-key",
  "api_hosts": ["generativelanguage.googleapis.com"]
}
```

- Before the first change in a conversation, prove access with a harmless read:

```text
python3 ~/workspace/custom-connectors/custom.gemini/bin/gemini.py list-models
```

## Credentials

- The registered connection holds the credential. Helpers import `/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py`, which returns an `hsurr:` surrogate and places it where the provider reads the key. Muse swaps in the real credential only on an approved request to a registered host.

- Never put a key, token, password or cookie in this doc, a helper, a command argument, an environment variable or a log. Never ask the user to paste one in chat.

- Keep redirects disabled on authenticated requests.

- On a 401 or 403, check the request first. Confirm that the helper attached the credential, that the host is registered and that the placement and scopes match.

- Only when a request that carried the credential is still rejected, call `credentials.request_api_access` with the details above and `"reconnect": true`.

## Guardrails agreed with the user

- The key belongs to a personal Google account project on the Free Tier with no billing account linked. Never set up billing or link a billing account without the user approving that specific spend first.

- The free tier lets Google use submitted content to improve its products and human reviewers may read it. Send only text the user explicitly designates for Gemini in that task.

- Never send confidential work material, customer information, personal information, health details, diary content or anything from saved memory as automatic context.

- Never run background or automatic Gemini calls. Call only inside a task the user asked for.

- The helper makes one call per run with no automatic retries. The thinking level defaults to `high` (set by the user on 2026-11-19, after judging Hydrogen at `low` to have basically no use case; `low` remains only for trivial connectivity tests). The output cap defaults to 20000 tokens with a numeric hard cap of 20000 (revised 2026-11-21 by the user: 20000 tokens / 10 minutes is the runaway threshold, so the cap is a circuit breaker, not a shaping tool; the earlier 8192 default dated from 2026-11-19, when the old 1024 default was found truncating thinking-model answers because thought tokens share the output budget — measured on 2026-11-19: low used 1,484 thought tokens, medium 2,469, xhigh 8,189). `--unlimited` omits `maxOutputTokens` so the model's own limit applies. Standing rule set by the user on 2026-11-19: whenever the thinking level is `high` or `xhigh`, the call is uncapped — the helper now applies this automatically when no numeric cap is given. For other thinking levels, use `--unlimited` only when the user explicitly instructs an uncapped call for that task. The ask timeout is 600 seconds (10 minutes, set by the user on 2026-11-19); the user noted on 2026-11-21 that 300 seconds may suffice — kept at 600 pending observed durations (the heaviest logged calls so far run about 200 seconds: G-043 ~205s, G-045 ~198s).

- Model selection when delegating work to external AIs (user's framework, 2026-11-19): for high-performance needs use Gemini Hydrogen at `medium` / `high` / `xhigh`; when Hydrogen's free-tier daily quota (20 requests/day, failed attempts included) is exhausted, fall back to OpenAI `gpt-6-luna` (the only OpenAI model that generates on the free plan). For easy work use Gemini Flash or Flash Lite (Lite is fastest but can drift from the stated evaluation criteria).

## List models

- List the models that support `generateContent` for this key and report whether `gemini-4-hydrogen` is among them. This read was verified on 2026-11-18 with HTTP 200 and `gemini-4-hydrogen` present.

```text
python3 ~/workspace/custom-connectors/custom.gemini/bin/gemini.py list-models
```

- The output fields are `http_status`, `generate_content_models` and `hydrogen_available`. There is no pagination handling because the helper prints the full list in one response.

## Ask one question

- Send one text prompt to a model and print its text answer plus token usage. Read the prompt from stdin so it does not sit in command arguments. This operation was verified on 2026-11-18 with `gemini-3.5-flash-lite`, which returned HTTP 200 and the correct answer to a test arithmetic question, and on 2026-11-19 with `gemini-4-hydrogen`, which returned HTTP 200 with a structured Japanese answer at thinking level `low`.

```text
printf '%s' '<prompt>' | python3 ~/workspace/custom-connectors/custom.gemini/bin/gemini.py ask --model gemini-4-hydrogen --thinking low --max-output-tokens 20000
```

- The flags are `--model` with a default of `gemini-4-hydrogen`, `--thinking` with values `low`, `medium`, `high` and `xhigh` and a default of `high`, and `--max-output-tokens` between 1 and 20000 (omit it to get the default behaviour: uncapped for `high` / `xhigh`, 20000 otherwise). `--unlimited` omits the cap entirely. Standing rule (user, 2026-11-19): `high` and `xhigh` calls are always uncapped; for other levels, only on the user's explicit instruction for that task. Note that `xhigh` thinking alone can exceed 8192 tokens on a material-heavy prompt, so `xhigh` effectively needs the uncapped mode.

- The output fields are `http_status`, `model`, `thinking_level`, `max_output_tokens` (the numeric cap, or `unlimited`), `text` and `usage` with prompt, output, thought and total token counts.

## Decisions API (Gemini Decision 1)

- `gemini-decision-1` is a classification-only model: it generates no text and returns calibrated probabilities. It is NOT a generateContent model, so `list-models` never shows it. Endpoint: `POST https://generativelanguage.googleapis.com/v1beta/decisions`, same key and credential as above. Verified working on the free tier with this key on 2026-11-19 (log G-026).
- Body: `{model, input, questions}` where each question has `type` (`noul` yes/no, `choice`, `score`) and `instructions`. Options and rubric levels both go in `criteria`: a map of option ID to description for `choice`, an array of level descriptions ordered low to high for `score`; for `noul`, optional `criteria` with `true_description` / `false_description`. Up to 1,000 questions share one input (max 262,144 tokens, multimodal). Output tokens are always 0.
- Free-tier limits (per project, separate from generateContent quotas): 200 requests/min, 50,000 tokens/min, 10,000 requests/day. Paid rate is $0.10 per 1M input tokens with no output charge. The free-tier data terms are the same as the rest of the Gemini API, so the non-confidential-only guardrail applies unchanged.
- Role in the division of labour: closed-set judgments inside a workflow — intent classification, categorisation, routing, policy checks, rubric scoring. Escalate low-confidence results to a generative model or a human; the model cannot explain its answers.
- Helper support: `gemini.py decide` reads one request JSON (`{input, questions}`) from stdin and prints `answers` plus `usage`. Added 2026-11-19 at the user's request, with the same one-call / no-retry discipline as `ask`. Example:

```text
python3 ~/workspace/custom-connectors/custom.gemini/bin/gemini.py decide < request.json
```

- Usage policy (user, 2026-11-19): use Decision 1 actively for simple everyday classification/judgment steps inside tasks already being worked on, instead of spending generative-model calls on them. The standing guardrails still bind: non-confidential text only (free-tier data terms), and no background or automatic calls — proactive use means inside an active task, not on a schedule.
- Practice note (measured in G-027): ask narrow, single-purpose questions. For mixed-content input, prefer one `noul` per topic over a forced single `choice`; treat low confidence as the escalation signal it is designed to be.

## Free-tier availability by model (measured 2026-11-19, log G-028 to G-032)

Being listed in `list-models` does not mean a free quota exists. Measured with this key:

- `gemini-4-hydrogen`: free tier works (20 requests/day; failed attempts count).
- `gemini-3.1-pro-preview`, `gemini-4-carbon`, `gemini-4-argon`: HTTP 429 with every free-tier metric at **limit: 0** — no free allocation on this project. Do not route work to them expecting free calls.
- `gemini-2.5-pro`: HTTP 404, no longer available to new users.
- `gemini-embedding-001` (endpoint `:embedContent`, not generateContent): works free — one call returned a 3072-dimension vector. Useful as retrieval plumbing (similarity search over non-confidential text) without spending generative quota. Helper support: `gemini.py embed` (added 2026-11-19, log G-034) reads one text from stdin, prints dimensions plus a short preview, and writes the full vector JSON only when `--out` names a file; `--task-type` passes embedContent's taskType through.
- Gemma 4 (`gemma-4-31b-it`, `gemma-4-26b-a4b-it`): measured 2026-11-19 (log G-035 to G-037) and NOT adopted. Judgments were correct, but each tiny call took 36 to 43 seconds, both models ignored a "JSON only" output instruction and emitted long English reasoning, and the 16K TPM makes the 14.4K RPD unusable in practice. They also reject `thinkingConfig` (HTTP 400), so the `ask` helper cannot call them as-is; no thinking-less mode was added, since the models earned no role.

## Free-tier limits from the project's own rate-limit page (user-supplied sheet, 2026-11-19)

Source: the user transcribed the AI Studio rate-limit page into the Drive sheet "gemini free tier rate limit list" on 2026-11-19; treat it as the quota reference for this project (values are RPM / TPM / RPD):

- `gemini-4-hydrogen`: 5 / 250K / 20 (the sheet showed 17 of 20 daily requests already used — matches the 2026-11-19 exhaustion; note the RPM is only 5, so bursts are capped too)
- `gemini-decision-1`: 200 / 50K / 10K
- `gemini-embedding-001` and Embedding 2: 100 / 30K / 1K each
- `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`: 15 / 250K / 500 — the roomiest generative fallback
- `gemini-2.5-flash`, `gemini-3-flash`, `gemini-3.6-flash`, `gemini-3.8-flash`: 5 / 250K / 20; `gemini-2.5-flash-lite`: 10 / 250K / 20
- `gemma-4-26b-a4b-it` and `gemma-4-31b-it`: 30 / 16K / 14.4K
- `gemini-3.1-pro`, `gemini-4-carbon`, `gemini-4-argon`, `gemini-2.5-pro`: 0 / 0 / 0 (confirms the limit: 0 measurements above)

## Call log

- Every `ask` call — success or failure — gets one entry in the call log at `~/workspace/goals/ai-3/files/gemini-call-log.md`, added by the caller right after the call (the helper itself writes no log). `decide` calls are logged the same way (started with G-026/G-027). The log's header defines the fields: datetime (JST), purpose, model, thinking level, output cap, prompt summary, usage (prompt / thought / output / total), result, and the response's gist. Fields that cannot be recovered are written as unknown, never guessed.
- Full texts live in pair files: one file per call in `~/workspace/goals/ai-3/files/gemini-calls/`, named `YYYYMMDD-HHMM_G-NNN_<slug>.md` (JST), containing a metadata header plus the full prompt and the full response (or the error, for failures) in two sections. A re-send of an identical prompt may reference the first call's file for the prompt text instead of duplicating it, but the new response must always be saved in full in that call's own pair file; any prompt difference (even an added section) must be recorded so the sent prompt is reconstructible. The log is the index; no separate index file is kept.
- The log exists so settings can be tuned from measured results and the multi-AI work can be written up later (user's request, 2026-11-19). `list-models` checks are not logged.

## Recover from errors

- HTTP 503 with status `UNAVAILABLE` and a high demand message means the model is temporarily overloaded. Standard flow (user decision, 2026-11-30): step down automatically without asking — Hydrogen `xhigh` → `high` → `medium` → Gemini Flash → Flash Lite, one attempt each, every attempt logged as usual. 503s still count toward Hydrogen's 20/day cap. If the daily quota itself is exhausted (429 / limit reached), skip the remaining Hydrogen steps and go straight to Flash. When reporting the result, always name the model that actually answered; if the ladder stepped down to Flash or Flash Lite, say so explicitly and never present the answer as Hydrogen's (user instruction, 2026-12-01). The full ladder is recorded in `~/workspace/goals/ai-3/files/external-ai-delegation-menu.md` §4.5. On 2026-11-18 both `gemini-4-hydrogen` and `gemini-3.8-flash` returned this while `gemini-3.5-flash-lite` answered normally.

- HTTP 404 with a message that a model is no longer available to new users means the model was retired for this account. Switch to the newer model the message names.

- A first call in a session can stall at the proxy and time out. Run the same harmless read once more before treating the connection as broken, because the verified `list-models` run succeeded on its second attempt.

- After a failed or timed-out change, check the current state with a read before trying again, because the first request may have completed.

## Limits

- This connector sends text prompts only. File upload, image or audio input, streaming, the Live API and image or audio generation are untested and out of scope until the user asks for them.

- Free tier rate limits are set per project and are shown in Google AI Studio for that project. The helper does not raise them and extra keys in the same project do not add quota.

## Related skills

- Use `muse.skill_search` to find other skills and `muse.connector_search` to find other connectors.
