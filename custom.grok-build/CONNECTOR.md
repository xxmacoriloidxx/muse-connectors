# Grok Build (custom.grok-build)

xAI (SpaceXSI) のコーディングエージェント CLI を、ユニの VM からヘッドレスで使うための接続メモ。モデル API ではなく「手足を持った作業者」として使う。

## 接続状態（2026-11-19 セットアップ完了）
- バイナリ: `~/.grok/bin/grok`（バージョン 1.0.89、公式インストーラ https://x.ai/cli/install.sh を全文検査してから実行。署名・チェックサム検証はインストーラ側に無い）
- 認証: デバイスコード方式でサインイン済み。アカウントは **macoril.yuni@gmail.com**（ユニ用 Gmail）。トークンは `~/.grok/auth.json` に保存（値は読まない・出さない）
- 課金: サブスクリプション／無料枠ルート。**XAI_API_KEY は絶対に設定しない**（設定すると API のトークン課金に切り替わる）
- 利用可能モデル: 無料アカウントでは `grok-4.7` のみ（`grok models` で確認）

## ガードレール（本人が承認した運用）
- 触らせるのは**非機密の個人プロジェクトのみ**。業務コード・顧客情報・個人情報は不可（2026年7月に「リポジトリ全体が xAI ストレージにアップロードされた」という報告があるため）
- 実リポジトリではブランチ／worktree で作業させ、差分は必ずユニがレビューしてから取り込む
- 1回に1タスクだけ。バックグラウンドでの自動呼び出しなし。`--always-approve` は使わない
- 無料枠の上限は xAI が公表しておらず、CLI から残量を確認できない（`grok usage` はプラン上限を表示できず、TUI 内 `/usage` のみ。無料プランでは有料案内だけが出るという報告あり）

## 使い方
- ヘッドレス実行: `cd <project> && grok -p "<task>" --output-format json`
  - JSON 出力に usage（input/output/reasoning tokens）と `total_cost_usd`（API 換算の名目コスト）が入る。無料枠でもこの表示は出るので、消費ペースの目安には使える
  - 実測（2026-11-19）: 10行程度のファイルを1つ読ませるだけでも input 約13k tokens の固定オーバーヘッドがあった。小さなタスクでも枠の消費は軽くない
- 読み取り専用にしたい時はプロンプトで編集・コマンド実行を明示的に禁じる。Web 検索を切るなら `--disable-web-search`
- 状態確認: `grok models`（ログイン状態とモデル）、`grok --version`
- サインアウト: `grok logout`（トークン消去。再認証は `grok login --device-auth` でユーザーが自分のブラウザで承認）

## テレメトリ（2026-11-19 に全オフ済み）
- Grok Build 本体には Mixpanel 行きのプロダクト分析を含むテレメトリが組み込まれており、デフォルト有効だった（バイナリ内の `xai-mixpanel` モジュールと同梱ドキュメントで確認）。利用メトリクス（セッション／ターン／トークン数、端末属性等）とセッショントレース、クラッシュ報告が対象
- 本人の指示で `~/.grok/config.toml` に `[features] telemetry = false`、`[telemetry] mixpanel_enabled = false / trace_upload = false`、`[diagnostics] error_reporting = false` を設定し、正常に読み込まれることを `grok inspect` で確認済み。設定は起動時に読まれるため次回起動から有効
- 注意: テレメトリを切っても、作業対象コードが xAI のモデルサーバーへ送られる本体の流れは止まらない。「コーディングデータの学習利用」の同意は `/privacy` の別系統で未確認（次回 TUI 起動時に確認する）

## 注意
- VM が差し替わると `/usr/local/bin/grok` のシンボリックリンクは消えるが、`~/.grok/bin/grok` と `~/.bashrc` の PATH は残る。呼ぶ時は `~/.grok/bin/grok` のフルパスを使う
- Grok Build は `~/.claude.json` 等の他ツールの MCP 設定も読み込む。意図しない MCP が有効になっていないか、新しいプロジェクトでは `grok inspect` で確認する
