# Google Colab CLI (custom.colab-cli)

Google 公式の Colab CLI（google-colab-cli）を、ユニの VM から使うための接続メモ。ブラウザ UI ではなくターミナルから Colab ランタイム（CPU / GPU / TPU）を確保・実行・回収・停止する。

## 接続状態（2026-11-19 セットアップ完了・実測検証済み）
- バージョン: google-colab-cli **0.8.0**（PyPI、Apache-2.0。公式リポジトリ github.com/googlecolab/google-colab-cli）
- インストール先: 専用 venv `~/workspace/tools/colab-cli-venv/`（uv も gcloud も VM に無いため venv 方式にした。公式推奨は `uv tool install google-colab-cli`）
- 呼び出し: ラッパー **`~/workspace/tools/colab`** 経由で使うこと（理由は下記のキーリング問題）
- 公式ドキュメント: MCP リファレンス https://developers.google.com/colab/api/reference/mcp / REST https://developers.google.com/colab/api/reference/rest / 紹介ブログ https://developers.googleblog.com/introducing-the-google-colab-cli/
- 同梱スキル: CLI 本体にエージェント向け SKILL.md（colab-operator）が同梱されている。`~/workspace/tools/colab skill` で表示できる。操作前に読むこと

## キーリング問題と回避策（重要）
- この VM には OS の Secret Service（D-Bus キーリング）が無く、CLI 既定の oauth2 トークン保存が失敗する（`keyring.backends.fail.Keyring`）
- 回避策: `keyrings.alt` のファイルキーリングを使う。ラッパーが `PYTHON_KEYRING_BACKEND=keyrings.alt.file.PlaintextKeyring` を設定する
- トークンの保存先: `~/.local/share/python_keyring/keyring_pass.cfg`（ファイル権限 600、平文）。gcloud の ADC ファイルと同じ「ユーザー専用ファイルに平文」という水準。トークン値そのものは読まない・出さない

## 認証
- アカウント: **macoril.yuni@gmail.com**（ユニ用 Google アカウント）以外では承認しない
- 方式: oauth2（既定）。初回は CLI が認可 URL を表示 → ブラウザで承認 → Google が表示する認可コードを CLI のプロンプトに入力する（redirect 先は sdk.cloud.google.com のコード表示ページ、localhost サーバー方式ではない）
- スコープ: openid / userinfo.profile / userinfo.email / cloud-platform / colaboratory / drive.file（CLI 既定のまま）
- 状態確認: `colab sessions`（読み取り専用）、`colab whoami`（隠しコマンド。メール・スコープ・有効期限を表示）
- 代替方式（未導入）: `--auth=adc` は gcloud が必要で VM に無い。必要になったら別途検討

## 使い方の要点（同梱 SKILL.md より）
- セッション作成は必ず名前付き: `colab new -s <name> --gpu T4`
- 対応 GPU: T4 / L4 / G4 / H100 / A100。**未対応の値を渡すと黙って A100 にフォールバックする**ので値は正確に
- `colab new` で 400 が返る = そのアクセラレータの quota / entitlement がない。T4 に落とすか CPU で再試行
- GPU の確保はアカウントのティア次第で、無料アカウントで T4 が取れる保証はない（公式スキルにも明記）
- 実行: `colab exec -s <name> -f script.py`、ファイル: `colab upload / download`、終了後は**必ず `colab stop -s <name>`**（アイドル VM はコンピュートユニットを消費する）
- `colab run --gpu T4 script.py` は確保→実行→停止を1コマンドで行う一回限りのジョブ用
- `colab drivemount` と `colab auth`（VM 側 GCP 認証）は対話 TTY が必要でエージェントからは実行不可。データの受け渡しは upload / download で行う
- 長時間ジョブ: MCP の execute_code は 600 秒で切れる設計だが、CLI の exec / run はその制約を受けない想定（LoRA 学習のような長時間処理は CLI で回す）

## ローカルパッチ（重要・アップデート時に再適用）
- 0.8.0 のままでは `colab new` が HTTP 411 Length Required で失敗する。Colab の `/tun/m/assign` と `/tun/m/unassign` は空ボディ POST を 411 で拒否するのに、CLI がボディなしで送るため
- 対処: `colab_cli/client.py` の POST 2か所（assign / unassign）に `data="{}"` を渡すパッチを適用済み。詳細とバックアップは `~/workspace/tools/colab-cli-patches/README.md`
- **`pip install -U google-colab-cli` で更新したらパッチは消えるので再適用すること**

## LoRA学習の実績メモ（2026-11-19、SDXL LoRA v1 完走）
- 無料枠のRAMは12GBしかない。kohya sd-scripts でSDXL学習を回す時は **`--lowram` が必須**（付けないとテキストエンコーダ読み込み時にOOMでSIGKILLされる）。カーネル再起動でRAMを空けてから起動し、データローダのワーカーは1に絞ると安定する
- `--cache_text_encoder_outputs` はTE学習と競合して即死する。`--network_train_unet_only` を併用すること
- 学習中のサンプル生成はT4のfp16パスで絵が壊れる（抽象的な縞模様になる）。LoRAの良否は学習サンプルで判断せず、推論専用セッションで別途検証する。推論は `madebyollin/sdxl-vae-fp16-fix` のVAEを使うこと。diffusersのpeft読み込みは torchao 0.10.0 がいると ImportError になるので `pip uninstall torchao` で回避
- `colab upload` は170MB級ファイルでSSLエラーになる。20MBに分割して上げ、ランタイム側で連結＋sha256照合するのが確実
- 実測: 39枚・512px・1170 steps のSDXL LoRA学習が約25分で完走（loss 0.29→0.10）。詳細は ~/workspace/yuni-lora/output-v1/RESULTS.md

## 検証状況（2026-11-19 実測）
- [x] インストールと `colab version` / `colab help` の動作
- [x] ファイルキーリングの読み書きテスト
- [x] OAuth 認証完了。`colab whoami` で macoril.yuni@gmail.com / oauth2 / 期待スコープを確認。別プロセスでの再実行でも再認証なしで通る（トークン永続化 OK）
- [x] `colab usage`: 無料アカウントのため compute units 残高 0.00（有料枠の概念。無料割当は別管理）
- [x] **2026-11-26 Google AI Plus 登録後に再測定: compute units 残高 80.00**（無料時は 0.00。Plus 特典としてユニットが付与されている実測。プラン表で言われる Plus 50/月とは一致しないため、内訳は未確認）。Google AI Pro は月200ユニットと各種情報源が報じているが、Google公式発表は GPU 機種名・ユニット数を明示していない（未検証）
- [x] **T4 確保成功**: `colab new -s t4test --gpu T4` が約6秒で READY。ランタイム内で torch.cuda.is_available() = True、デバイス Tesla T4（VRAM 15,360MiB、ドライバ 580.82 / CUDA 13.0、ランタイム側 Python 3.13.16）
- [x] 検証後に `colab stop -s t4test` で停止し、`colab sessions` でセッションなしを確認済み

## 運用メモ（2026-11-19 診断テストで判明）
- **このVMの /tmp は 512MB の tmpfs**。170MB級ファイルを複数 split すると満杯になり、分割もCLIのアップロードも静かに失敗しうる。大きな分割ファイルは `~/workspace/` 配下に作ること。アップロードは出力を潰さず1件ずつ確認し、リモート側の実ファイル数・サイズで検証する（スクリプト側のハッシュ照合が最後の砦）
- サービス再起動で /tmp の中身は消える。前提にしない

## Lessons from LoRA v2 (2026-11-26)
- **`colab exec` submissions can silently never start or wedge for hours** (happened twice: training session lora2 monitoring, and the select session's first run — kernel idle, zero output, GPU 0%). The upload/download file channels stayed healthy throughout. Robust pattern: upload the script, launch it DETACHED from a tiny exec (`subprocess.Popen(..., start_new_session=True)` writing to a log file in /content), then monitor by downloading the log and output files. Short probe execs may still answer while long ones hang.
- **Uploads to nested remote paths fail with HTTP 500** (contents API needs the parent dir to exist). Upload flat into /content with encoded names (e.g. `pv2_s00000130_part_00`) and reassemble in-kernel.
- **diffusers 0.42**: `pipe.set_adapters([], adapter_weights=[])` raises `KeyError: 'unet'`. For a no-LoRA control, set an adapter with weight 0.0 instead.
- Idle sessions burn paid units the same as busy ones (T4 = 1.24 units/hr measured on AI Plus). Stop sessions the moment outputs are downloaded.
