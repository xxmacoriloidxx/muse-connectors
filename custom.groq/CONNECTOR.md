# Groq

- `custom.groq` connects Muse to the Groq API, which serves open models on Groq LPU hardware through an OpenAI compatible REST API. It authenticates with the registered `api_key` credential and calls only `api.groq.com`.

- The helper is `~/workspace/custom-connectors/custom.groq/bin/groq.py`. It lists models and sends one guarded text prompt per run.

- Groq the company is unrelated to xAI Grok. Groq hosts other providers' open models, and the model names in the catalog carry their provider prefixes.

## Connect

- The connection was registered with `credentials.request_api_access` and these details. Reuse them to reconnect:

```json
{
  "provider": "groq",
  "auth_scheme": "api_key",
  "placement": "bearer_header",
  "api_hosts": ["api.groq.com"]
}
```

- Before the first change in a conversation, prove access with a harmless read:

```text
python3 ~/workspace/custom-connectors/custom.groq/bin/groq.py list-models
```

## Credentials

- The registered connection holds the credential. Helpers import `/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py`, which returns an `hsurr:` surrogate and places it where the provider reads the key. Muse swaps in the real credential only on an approved request to a registered host.

- Never put a key, token, password or cookie in this doc, a helper, a command argument, an environment variable or a log. Never ask the user to paste one in chat.

- Keep redirects disabled on authenticated requests.

- On a 401 or 403, check the request first. Confirm that the helper attached the credential, that the host is registered and that the placement and scopes match.

- Only when a request that carried the credential is still rejected, call `credentials.request_api_access` with the details above and `"reconnect": true`.

## Guardrails agreed with the user

- Send only text the user explicitly designates for Groq in that task. Never send confidential work material, customer information, personal information, health details, diary content or anything from saved memory as automatic context.

- Never run background or automatic Groq calls. Call only inside a task the user asked for, one call per run, with no automatic retries.

- The key belongs to a free tier account. Never set up billing or move to a paid plan without the user approving that specific spend first.

- Groq's data handling policy for the free tier, including whether submitted content is retained or used for training, has not been verified from official sources yet. Treat the free tier as if submitted content may be read by the provider, and keep the non-confidential rule strict until the policy is confirmed.

- The output cap defaults to 20000 tokens. The cap is a circuit breaker against runaway generation, not a shaping tool.

## List models

- List the models the key can call and print their IDs in sorted order:

```text
python3 ~/workspace/custom-connectors/custom.groq/bin/groq.py list-models
```

- The output fields are `status`, `count` and `models`. This read was verified on 2026-12-07 with HTTP 200, 11 models and a response time under one second.

- The catalog measured on 2026-12-07 held `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `openai/gpt-oss-safeguard-20b` and `qwen/qwen3.8-27b` as the text generation models, plus `allam-2-7b`, two Canopy Labs Orpheus speech models, two Meta Llama Prompt Guard classifiers and two Whisper transcription models.

- No Llama chat model was in the catalog at measurement time. `meta-llama/llama-3.3-70b-versatile` was absent, and the Qwen entry is `qwen/qwen3.8-27b`, not the older `qwen/qwen3-32b`. Recheck with list-models before relying on any model name, because the catalog rotates.

## Ask one question

- Send one text prompt to a model and print the chat completion as JSON. Read the prompt from stdin so it does not sit in command arguments, and always name the model explicitly:

```text
printf '%s' '<prompt>' | python3 ~/workspace/custom-connectors/custom.groq/bin/groq.py ask --model openai/gpt-oss-120b --max-output 20000
```

- The flags are `--model`, which is required, and `--max-output` with a default of 20000. The ask timeout is 300 seconds.

- The output is the raw chat completion JSON with a leading `status` field. Read the answer from `choices[0].message.content` and the token counts from `usage`, which also carries timing fields and a reasoning token count for reasoning models.

- This operation was verified on 2026-12-07 with `openai/gpt-oss-120b`, which answered a 2774 character Japanese review prompt in about 15 seconds with 9000 total tokens. The full record is Q-001 in the call log.

## 依頼のコツ（Q-001 実測に基づく、2026-12-07）

gpt-oss-120b の実測特性：構造化・網羅・具体策の量は強い（観点フルカバー、回答 9,584字）が、ピンポイントの事実の暗記は弱く、自信を持って誤る。法令レビューで刑法第130条を「わいせつ物頒布等」と誤認（正しくは第175条）、特商法の通信販売表示を第5条と誤記（正しくは第11条）、出典のない統計（「約70%」等）を断定した。また completion のうち推論トークンは 47 と少なく、ほぼ即答型だった。

- 役割は「構造レビュー・論点出し・チェックリスト化・叩き台の量産」まで。条文番号・統計・固有名詞などの事実は、回答をそのまま引用せず一次情報で裏取りする。
- 法令・数値が絡む依頼では、プロンプトに明示する：「条文番号や数値に出典を示せない場合は『不確か』と書くこと」「出典のない統計・割合は出さないこと」。
- 可能なら根拠資料（条文テキスト等）をプロンプト側で渡し、その範囲で推論させる。渡せない論点は「事実確認は別系統で行う前提で、構造と論点だけを出す」よう依頼範囲を切る。
- 実験の前提条件（対象ジャンル等）をプロンプト冒頭で固定し、「前提を変える提案は代替案として分離して書く」よう指定する（Q-001 では前提外のジャンル乗り換えを本筋として推された）。
- 回答内の自己矛盾（観点別の判定と総合判定の食い違い）がないか、統合時に必ず突き合わせる。

## Call log

- Every `ask` call, success or failure, gets one entry in the call log at `~/workspace/goals/ai-3/files/groq-call-log.md`, added by the caller right after the call. The helper itself writes no log.

- Full texts live in pair files, one file per call in `~/workspace/goals/ai-3/files/groq-calls/`, named `YYYYMMDD-HHMM_Q-NNN_<slug>.md` in JST. Each pair file holds a metadata header plus the full prompt and the full response, or the error for a failure.

- The log's header defines the record rules and the cleanup plan. `list-models` checks are not logged.

## Recover from errors

- A first call in a session can stall at the proxy and time out. Run the same harmless read once more before treating the connection as broken. This happened on the first list-models call on 2026-12-07 and cleared on the next attempt.

- HTTP 403 with the message `error code: 1010` means the Groq edge refused the request signature before authentication. The urllib default User-Agent triggers it, so the helper sends an explicit User-Agent header. If 1010 returns, check that header is still set before suspecting the credential.

- HTTP 401 means the credential was rejected. Check that the helper attached the credential, that the host is registered and that the placement matches before reconnecting.

- HTTP 429 means a rate limit was reached. Do not retry automatically. Report the limit and let the user or a later task decide when to call again.

- After a failed or timed-out change, check the current state with a read before trying again, because the first request may have completed.

## Limits

- This connector sends text prompts only. Speech transcription, text to speech and the Prompt Guard classifiers in the catalog are untested and out of scope until the user asks for them.

- Free tier rate limits are set per model and were not verified from official Groq documentation during setup. The figures in circulation, such as 1000 requests per day for the larger models, are third party reports. Treat them as unverified.

- Catalog availability changes without notice. A model that answers today may be removed or renamed, so a 404 or model-not-found error means recheck list-models, not a broken connection.

## Related skills

- Use `muse.skill_search` to find other skills and `muse.connector_search` to find other connectors.
