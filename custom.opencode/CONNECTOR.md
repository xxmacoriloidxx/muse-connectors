# OpenCode (custom.opencode)

オープンソースのコーディングエージェント CLI。キーなしで使える無料モデル（OpenCode Console/Zen ゲートウェイ経由）と BYOK が売り。2026-11-19 に導入を試みたが、現状この VM では実作業に使えていない。状態は以下の通り。

## 接続状態（2026-11-19 時点）
- バイナリ: `~/.opencode/bin/opencode`（v2.3.2、公式インストーラ https://opencode.ai/v2/install を検査してから `--no-modify-path` で実行。npm レジストリから取得し `~/.opencode/bin` に配置するだけの内容だった）
- `opencode models` は正常動作し、無料モデル12件を確認: beam-free / big-pickle / deepseek-v4.1-flash-free / flint-40b-free / glm-5.3-flash-free / hy4-flash-free / iceman-free / inkling-2-small-free / longcat-2.5-free / mimo-v2.6-flash-free / nemotron-3.5-lightning-free / nemotron-3.5-super-vl-free
- Zen ゲートウェイ自体への疎通はある: `curl https://opencode.ai/zen/v1/models` は HTTP 200（約1.2秒）

## 未解決の問題: ヘッドレス実行がハングする
- `opencode run -m opencode/<free-model> "<prompt>"` が3回とも応答を返さずタイムアウト（240s / 150s / 120s）。`--standalone` でも同じ
- ログ（`~/.local/share/opencode/log/opencode.log`）では CLI は "cli starting" まで進み、サーバー子プロセス（`opencode serve --stdio`）は起動するが、セッション作成やモデル呼び出しの記録が一切出ないまま止まる。ファイル編集などの副作用はなし
- 原因は未特定。サーバーがホーム配下全体をウォッチ対象にしていた形跡はあるが、それが直接原因かは未確認
- 次に試すなら: git 初期化した小さなディレクトリで実行、ログレベル debug での起動直後の動きの追跡、バージョンを変えた再インストール、あたり

## 位置づけ
- コーディング作業者の座は Grok Build（custom.grok-build）が稼働中のため、OpenCode は急ぎではない。上の問題が解けるまでは「導入済み・未稼働」として扱う
- BYOK で Gemini キーを指す案も、実行が通ってから検討する（なお Gemini キーはカスタムコネクタの代理資格情報方式で保管されており、生の値を OpenCode の環境変数へ渡すことはできない。OpenCode 側で使うなら別途キーの渡し方の設計が要る）
