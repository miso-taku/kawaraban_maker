# 時空報知堂

歴史を、あの日のニュースに。

歴史上の出来事をもとに、生成AIで江戸時代風の瓦版や立て札を作成するWebアプリです。史実をベースに創作を加え、当時の視点から出来事を伝えます。

現在は開発準備段階です。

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

以下はリポジトリ直下で実行します。依存関係の定義ファイルとフロントエンドの作成後に実行してください。

```powershell
uv python install 3.12
uv sync
uv run playwright install chromium

cd frontend
npm install
cd ..
```

### 環境変数

リポジトリ直下に `.env` を作成します。

```dotenv
OPENAI_API_KEY=your_api_key
```

`.env`、生成画像、ローカルDBはGitの管理対象外とします。APIキーはバックエンドのみで使用します。

## 起動方法（予定）

バックエンドとフロントエンドを別々のターミナルで起動します。

```powershell
# Backend（リポジトリ直下）
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
# Frontend（リポジトリ直下から）
cd frontend
npm run dev -- --host 127.0.0.1
```

ブラウザで http://localhost:5173 を開きます。

## 開発方針

- まずは動くプロトタイプを作成し、その後テストと品質改善を進める。
- 個人利用を前提とし、ローカル環境でのみ実行する。
- 生成物は史実と創作を区別し、参考資料を明示する。
- 詳細仕様は `requirements.md` を参照する。

※ セットアップ・起動手順は予定です。実装完了後に実際の構成に合わせて更新します。
