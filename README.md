# 時空報知堂

歴史を、あの日のニュースに。

歴史上の出来事をもとに、生成AIで江戸時代風の瓦版や立て札を作成するWebアプリです。史実をベースに創作を加え、当時の視点から出来事を伝えます。

現在は開発中です（実装の進み具合は `docs/implementation-roadmap.md` を参照）。

## 技術スタック

- Backend: Python 3.12 / FastAPI / uv
- Frontend: React / TypeScript / Vite / npm
- AI: PydanticAI / Pydantic Graph / OpenAI API
- 画像出力: HTML / CSS / Playwright
- データ管理: SQLite / ローカルファイル

## 開発環境の準備

### 前提条件

- Git
- uv
- Node.js（LTS版）と npm
- OpenAI APIキー

### セットアップ（Windows PowerShell）

リポジトリ直下で実行します。

```powershell
uv python install 3.12
uv sync

cd frontend
npm install
cd ..
```

組版（完成画像の作成）にはブラウザを使います。Playwright 同梱の Chromium を用意してください。

```powershell
uv run playwright install chromium
```

Chromium がない場合は、インストール済みの Microsoft Edge、次に Google Chrome を代わりに使います。どれも起動できない場合、組版はエラーになり、組版のテスト（`typesetting` マーカー）はスキップされます。

### 環境変数

`.env.example` をコピーして、リポジトリ直下に `.env` を作成します。

```powershell
Copy-Item .env.example .env
```

| 変数 | 内容 | 既定値 |
| --- | --- | --- |
| `OPENAI_API_KEY` | OpenAI APIキー | なし |
| `KAWARABAN_DATA_DIR` | データ（DB・画像・ログ）の保存先 | `data` |
| `KAWARABAN_PORT` | APIサーバーのポート | `8000` |
| `KAWARABAN_FAKE_AI` | `true` でAIを呼ばずに動かす | `false` |

考証のしきい値・自動修正の上限・紙面のサイズは `config/default.toml` で設定します。

`.env`、生成画像、ローカルDB（`data/`）はGitの管理対象外とします。APIキーはバックエンドのみで使用し、ログには伏せ字で出力されます。

## 起動方法

コマンドはリポジトリ直下で実行します。サーバーは `127.0.0.1` でのみ待ち受けます。

### フロントエンドをビルドして使う

```powershell
cd frontend
npm run build
cd ..
uv run kawaraban
```

ブラウザで http://127.0.0.1:8000 を開きます。

### スクリプトで開発用に一括起動する

バックエンドとフロントエンドを、別々のウィンドウでまとめて起動します（`frontend/node_modules` がなければ `npm install` も実行します）。

```powershell
.\scripts\start-dev.ps1
```

APIキーなしで試すときは `-FakeAi` を付けます。

```powershell
.\scripts\start-dev.ps1 -FakeAi
```

ブラウザで http://127.0.0.1:5173 を開きます。止めるときは、各ウィンドウで Ctrl+C を押すか、閉じてください。実行ポリシーで拒否される場合は、`powershell -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1` で実行します。

### 開発時（バックエンドとフロントエンドを別々に起動）

```powershell
# Backend（コード変更で自動再起動）
uv run kawaraban --reload
```

```powershell
# Frontend（/api は 127.0.0.1:8000 へプロキシされる）
cd frontend
npm run dev
```

ブラウザで http://127.0.0.1:5173 を開きます。

`kawaraban` コマンドのオプションは `--port`（ポート）、`--reload`（自動再起動）、`--fake-ai`（AIを呼ばずに動かす）です。

### フェイクAIで生成を試す（APIキー不要）

`OPENAI_API_KEY` を設定すると、5つのAIエージェントがすべて本物になります。APIキーなしで操作を試す・LTのリハーサルをするときは、フェイクAI（決まった応答を返し、外部APIを呼ばない）で起動します。APIキーもフェイクAIもない起動では、生成は「AIエージェントが設定されていません」の失敗になります。

```powershell
uv run kawaraban --fake-ai
```

別のターミナルから、新規生成を開始してジョブの状態を確認します（PowerShell では本文をUTF-8で送るため `Invoke-RestMethod` を使います）。

```powershell
$job = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/generation-jobs -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes('{"event":"黒船来航","medium":"kawaraban"}'))
```

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/generation-jobs/$($job.job_id)"
```

`status` が `succeeded` になると、`result` に作品IDとバージョン番号が入ります（数秒で完了します）。出来事名に次の語を含めると、失敗や自動修正の経路を試せます。

| 出来事名に含める語 | 動き |
| --- | --- |
| `存在しない` | 歴史調査で出来事を特定できず失敗する（再試行不可） |
| `資料不足` | 参考資料が足りず失敗する（再試行不可） |
| `要修正` | 初回の歴史考証で本文の修正を求められ、自動修正してから完成する |

組版にはブラウザ（同梱Chromium → Edge → Chrome の順に試す）を使います。どれも起動できない場合、アプリは起動しますが、生成は組版の工程で失敗します。

## LTデモの手順

事前に `cd frontend && npm run build` を済ませておきます（本番と同じ1プロセスで動きます）。リハーサルはフェイクAI、本番は `OPENAI_API_KEY` を設定して起動します。

```powershell
uv run kawaraban --fake-ai
```

http://127.0.0.1:8000 を開き、次の順に操作します。

1. **新規生成**: 出来事（例: 黒船来航）と媒体を選んで生成し、進捗を見せる
2. **紙面の確認**: 完成した瓦版を表示し、立て札も同じ題材で生成して見比べる
3. **部分再生成**: 見出しや挿絵を、追加指示を付けて作り直す。元の版も残る
4. **手動編集**: 見出し・本文などを直接書き換えて保存する（枠に収まらないと案内が出る）
5. **PNG保存**: 完成画像を保存する
6. **履歴と歴史解説**: 過去の版を開き、史実・推察・創作の区別と参考資料を見せる
7. **失敗の見せ方（フェイクAIのみ）**: 出来事名に「資料不足」を含めると失敗し、既存の作品は変わらない

受け入れシナリオ（AC-01〜AC-09）は次のコマンドで自動確認できます（外部APIは呼びません。ブラウザがなければ組版で失敗するためスキップされます）。

```powershell
uv run pytest tests/e2e
```

## データの保存とバックアップ

作品・生成ジョブは `data/kawaraban.sqlite3`、画像は `data/assets/` に保存します（`KAWARABAN_DATA_DIR` で変更可能）。`data/` はローカルのNTFSドライブに置いてください（画像の保存にハードリンクを使うため、FAT/exFATやネットワーク共有では保存できません）。

起動時に次の処理を自動で行います。

- 前回のバックアップから24時間以上たっていれば、DBを `data/backups/kawaraban-YYYYMMDD-HHMMSS.sqlite3`（UTC）に複製します。最新7世代を残します。
- DBの構造の更新（マイグレーション）があれば、適用前に必ずバックアップします。

**復元手順**: アプリを停止し、`data/kawaraban.sqlite3` を残したいバックアップファイルで置き換えてから起動します。同じフォルダに `kawaraban.sqlite3-wal`・`kawaraban.sqlite3-shm` があれば削除してください。画像は上書きされないため、DBを戻しても画像はそのまま使えます。PCを移行するときは `data/` フォルダごとコピーします。

## 品質チェック

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run lint-imports
```

```powershell
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

## 開発方針

- 設計はドメイン駆動設計（DDD）、実装はテスト駆動開発（TDD）で進める。
- 個人利用を前提とし、ローカル環境でのみ実行する。
- 生成物は史実と創作を区別し、参考資料を明示する。
- 詳細仕様は `docs/`（要求定義・機能設計・アーキテクチャ等）を参照する。

