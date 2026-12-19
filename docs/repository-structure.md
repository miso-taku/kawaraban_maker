# リポジトリ構造定義書 (Repository Structure Document)

| 文書情報 | 内容 |
| --- | --- |
| 文書名 | 時空報知堂 リポジトリ構造定義書 |
| 文書バージョン | 1.0（初版） |
| 作成日 | 2026年12月19日 |
| 源泉 | `docs/functional-design.md` v1.0、`docs/architecture.md` v1.0 |

> 本書は、アーキテクチャ設計書で定めたDDDの4層構造と技術構成を、具体的なディレクトリ・ファイル配置に落とし込む。
> パッケージ名は `kawaraban_maker` とする（リポジトリ名に合わせる）。
> ファイル名・クラス名には `docs/glossary.md` の英語名を使う。

---

## 1. プロジェクト構造

```
kawaraban_maker/
├── pyproject.toml              # プロジェクト定義・ツール設定（ruff / mypy / pytest / import-linter）
├── uv.lock                     # 依存関係ロック（uvが自動生成・手動編集禁止）
├── .python-version             # Python 3.12
├── .env.example                # 環境変数のキー名の見本（値は書かない）
├── README.md                   # 起動手順・初回セットアップ
├── CLAUDE.md                   # Claude Code向けプロジェクトメモリ
├── src/
│   └── kawaraban_maker/        # バックエンド（Python / FastAPI）
│       ├── domain/             # ドメイン層: 作品集約・生成ジョブ集約・ドメインサービス・リポジトリIF
│       ├── application/        # アプリケーション層: ユースケース・ポート・DTO
│       ├── infrastructure/     # インフラ層: SQLite・画像素材・AIエージェント・ワークフロー・組版
│       └── presentation/       # プレゼンテーション層: REST API・起動処理
├── tests/                      # バックエンドのテスト
│   ├── unit/                   # ユニットテスト（src と同じ構造）
│   ├── integration/            # 統合テスト（SQLite・API・ワークフロー・組版）
│   ├── fakes/                  # テスト用のインメモリ実装・フェイク
│   ├── e2e/test_acceptance.py              # @pytest.mark.typesetting（AC-01〜AC-09。build_app + フェイクAI + 実SQLite + ブラウザ）
└── ai_eval/                # AI品質評価（有料API・手動実行）
├── frontend/                   # フロントエンド（React / TypeScript / Vite）
├── config/                     # アプリケーション設定（モデル・しきい値・単価表）
├── scripts/                    # 開発用スクリプト（既定の背景の生成、OpenAPIスキーマの書き出しなど。アプリ本体からは使わない）
├── data/                       # 実行時データ（Git管理外）
├── docs/                       # 永続ドキュメント
├── tools/                      # 開発支援ツール（既存: dashboard）
├── .steering/                  # 作業単位のドキュメント（Git管理外）
└── .claude/                    # Claude Code設定（コマンド・スキル・ガイド・エージェント）
```

`src/` と `tests/` はアプリケーション本体専用とし、開発支援ツールは `tools/` に置く（既存の方針を引き継ぐ）。

---

## 2. ディレクトリ詳細

### 2.1 src/kawaraban_maker/domain/（ドメイン層）

**役割**: ビジネスルールと不変条件。作品・バージョン・生成ジョブ・値オブジェクト・ドメインサービス・リポジトリインターフェース。

**依存関係**:
- 依存可能: 標準ライブラリのみ
- 依存禁止: `application` / `infrastructure` / `presentation`、Pydantic・FastAPI・sqlite3等の外部ライブラリ（import-linterで検査）

**構造**:
```
domain/
├── __init__.py
├── exceptions.py                       # DomainError と派生例外
├── models/
│   ├── shared/                         # 両集約で使う値オブジェクト
│   │   ├── event_query.py              # EventQuery（出来事名）
│   │   ├── medium.py                   # Medium, ElementKind, MediumSpec, LengthRange
│   │   ├── publisher.py                # Publisher（発行元）
│   │   ├── generation_settings.py      # GenerationSettings（生成設定）
│   │   └── review_result.py            # ReviewResult, Finding, QualityItem, ReviewVerdict
│   ├── work/                           # 作品集約
│   │   ├── work.py                     # Work（集約ルート）
│   │   ├── version.py                  # Version
│   │   ├── version_origin.py           # VersionOrigin, VersionOriginKind
│   │   ├── version_draft.py            # VersionDraft, ElementChanges
│   │   ├── article.py                  # Article（記事）
│   │   ├── historical_date.py          # HistoricalDate, DatePrecision, WarekiDate
│   │   ├── issue_date.py               # IssueDate（発行日）
│   │   ├── historical_research.py      # HistoricalResearch, ReportingPoint, LaterDevelopment
│   │   ├── source.py                   # Source（参考資料）
│   │   ├── claim.py                    # Claim, ClaimKind（記述）
│   │   ├── image_asset.py              # ImageAsset, ImageAssetSet, AssetKind, AssetOrigin
│   │   └── layout_report.py            # LayoutReport（組版の検査結果）
│   └── generation_job/                 # 生成ジョブ集約
│       ├── generation_job.py           # GenerationJob（集約ルート）, NextAction
│       ├── job_status.py               # JobKind, JobStatus, JobStep
│       ├── failure_reason.py           # FailureReason
│       ├── usage_record.py             # UsageRecord
│       ├── model_price.py              # ModelPrice, PriceTable（単価表。概算費用の計算）
│       └── editorial_plan.py           # EditorialPlan（編集方針）
├── services/                           # ドメインサービス
│   ├── generation_concurrency_policy.py  # 同時生成は1件
│   ├── research_sufficiency_policy.py    # 調査結果の受け入れ（特定不能・資料不足の判定）
│   ├── issue_date_notation.py          # 発行日の表記（和暦・紀元前・漢数字）
│   ├── historical_date_notation.py     # 歴史解説の日付表記（西暦・和暦の併記）
│   ├── japanese_calendar.py            # JapaneseCalendar（和暦変換のIF）
│   ├── kanji_numeral.py                # 漢数字（位取りあり・なし）
│   ├── version_draft_factory.py        # 元バージョンから新バージョンの中身を作る
│   └── font_scale_policy.py            # 組版の文字サイズ調整の手順と下限
└── repositories/                       # リポジトリIF（抽象基底クラス）
    ├── work_repository.py              # WorkRepository
    ├── generation_job_repository.py    # GenerationJobRepository
    └── asset_store.py                  # AssetStore
```

**命名規則**:
- 1ファイルに、密接に関係するクラス（集約ルートとその列挙型など）をまとめてよい。300行を超えたら分割する。
- 集約ごとにサブパッケージ（`work/`、`generation_job/`）を作る。他の集約のエンティティをimportしない（ID参照）。`shared/` の値オブジェクトは両方からimportしてよい。

### 2.2 src/kawaraban_maker/application/（アプリケーション層）

**役割**: ユースケースの手順調整とトランザクション境界。外部サービス（AI・組版・読み取りクエリ・時刻）のポートを定義する。

**依存関係**:
- 依存可能: `domain`、標準ライブラリ
- 依存禁止: `infrastructure` / `presentation`、外部ライブラリ

**構造**:
```
application/
├── usecases/                           # 1ユースケース = 1ファイル = 1クラス
│   ├── start_new_work_generation.py    # UC-01 StartNewWorkGeneration
│   ├── run_generation_job.py           # UC-02 RunGenerationJob
│   ├── get_generation_job.py           # UC-03 GetGenerationJob
│   ├── get_active_generation_job.py    # GetActiveGenerationJob（画面の再読み込み時の復帰用）
│   ├── start_regeneration.py           # UC-04/05 StartRegeneration（文章・画像の部分再生成）
│   ├── edit_version_manually.py        # UC-06 EditVersionManually
│   ├── list_works.py                   # UC-07 ListWorks
│   ├── get_work.py                     # GetWork（作品とバージョン一覧）
│   ├── get_work_version.py             # UC-08 GetWorkVersion
│   ├── get_historical_commentary.py    # UC-09 GetHistoricalCommentary
│   ├── download_finished_image.py      # UC-10 DownloadFinishedImage
│   ├── get_asset.py                    # GetAsset（画像素材の取得）
│   ├── cancel_generation_job.py        # UC-11 CancelGenerationJob（P1）
│   ├── retry_generation_job.py         # UC-12 RetryGenerationJob（P1）
│   ├── delete_work.py                  # UC-13 DeleteWork（P1）
│   ├── replace_image_with_upload.py    # UC-14 ReplaceImageWithUpload（P1）
│   └── recover_interrupted_jobs.py     # UC-15 RecoverInterruptedJobs
├── ports/                              # 外部サービスのIF（抽象基底クラス）
│   ├── agent_result.py                 # AgentResult（出力と利用量）, AIServiceError
│   ├── history_researcher.py           # HistoryResearcher
│   ├── editor_in_chief.py              # EditorInChief
│   ├── reporter.py                     # Reporter, WrittenArticle, RevisionRequest
│   ├── illustrator.py                  # Illustrator, GeneratedImage
│   ├── historical_reviewer.py          # HistoricalReviewer
│   ├── typesetter.py                   # Typesetter
│   ├── generation_workflow.py          # GenerationWorkflow, GenerationFailedError
│   ├── job_launcher.py                 # JobLauncher（ジョブをバックグラウンドで起動する）
│   ├── work_query_service.py           # WorkQueryService, WorkSummary
│   └── clock.py                        # Clock
├── dto/                                # ユースケースの入出力（frozen dataclass）
│   ├── generation_requests.py          # NewWorkRequest, RegenerationRequest, ManualEditRequest
│   ├── views.py                        # JobView
│   ├── work_list_view.py               # WorkListView
│   ├── work_views.py                   # WorkView, WorkVersionView
│   └── commentary_views.py             # CommentaryView（歴史解説）
└── errors.py                           # InvalidInputError（FieldError）, JobNotFoundError 等
```

**命名規則**:
- ユースケースは「動詞 + 目的語」のクラス名で、`execute()` メソッドを1つ持つ。
- ポートは役割名（名詞）とし、実装クラス名には方式を前置する（`HistoryResearcher` → `OpenAIHistoryResearcher`）。

### 2.3 src/kawaraban_maker/infrastructure/（インフラ層）

**役割**: リポジトリ・ポートの実装と技術詳細。外部サービスとの腐敗防止層。

**依存関係**:
- 依存可能: `domain`、`application.ports` / `application.dto`、外部ライブラリ
- 依存禁止: `presentation`、`application.usecases`（ユースケースの呼び出しはpresentationの起動処理または `JobRunner` への注入で行う）

**構造**:
```
infrastructure/
├── config/
│   ├── settings.py                     # Settings（pydantic-settings: .env と config/*.toml。モデル名・AI呼び出しの設定を含む）
│   └── pricing.py                      # config/pricing.toml → PriceTable
├── logging/
│   └── setup.py                        # ログ設定・APIキーの伏せ字フィルター
├── persistence/                        # SQLite
│   ├── connection.py                   # SqliteDatabase（WAL・外部キー・busy_timeout・トランザクション）
│   ├── migrator.py                     # 番号付きSQLの適用
│   ├── backup.py                       # オンラインバックアップと世代管理
│   ├── database_setup.py               # 起動時のバックアップとマイグレーション
│   ├── migrations/
│   │   └── 0001_initial.sql
│   ├── sqlite_work_repository.py       # SqliteWorkRepository
│   ├── sqlite_generation_job_repository.py
│   ├── sqlite_work_query_service.py    # SqliteWorkQueryService（読み取りモデル）
│   ├── codecs.py                       # 値オブジェクト ⇔ 列値・JSONの変換
│   └── version_rows.py                 # バージョン ⇔ versions と関連テーブルの行
├── assets/
│   ├── png.py                          # PNGのサイズ読み取り
│   └── local_asset_store.py            # LocalAssetStore（write-once）
├── ai/                                 # AIエージェント（PydanticAI + OpenAI）
│   ├── agents/
│   │   ├── structured_agent.py         # StructuredAgent（構造化出力の共通部品。出力の再要求1回・例外の分類）
│   │   ├── openai_history_researcher.py
│   │   ├── openai_editor_in_chief.py
│   │   ├── openai_reporter.py
│   │   ├── openai_illustrator.py
│   │   └── openai_historical_reviewer.py
│   ├── schemas/                        # AIの構造化出力（Pydanticモデル）
│   ├── mappers/                        # 構造化出力 → ドメインの値オブジェクト
│   ├── prompts/                        # プロンプト本文（役割ごと・バージョンごと）と、歴史調査・媒体仕様の描画（research_prompt.py・medium_prompt.py・plan_prompt.py・article_prompt.py）
│   │   ├── history_researcher/v1.md
│   │   ├── editor_in_chief/v1.md
│   │   ├── reporter/v1.md
│   │   ├── illustrator/v1.md
│   │   └── historical_reviewer/v1.md
│   ├── image_generation.py             # OpenAIImageGenerator（画像生成APIでPNGを生成。空・不正PNGは再試行可能なエラー）
│   ├── image_fit.py                    # fit_png（生成画像を紙面のサイズに中央で切り抜く）
│   ├── web_search.py                   # WebSearcher・SearchHit（Web検索で実際に取得した資料。参考資料の候補）
│   ├── usage.py                        # 利用量 → UsageRecord、単価表からの概算費用
│   ├── retry.py                        # 指数バックオフ・エラー分類
│   ├── unconfigured.py                 # 未設定のエージェント（APIキーもフェイクAIもない起動で使う。呼ぶと失敗する）
│   └── fake/                           # フェイクAI（E2E・デモ用。外部APIを呼ばない）
│       └── fake_agents.py              # 決定的な5役と FAKE_MODEL_NAMES（「存在しない」「資料不足」「要修正」で失敗・修正を再現）
├── workflow/                           # 生成ワークフロー（Pydantic Graph）
│   ├── pydantic_graph_workflow.py      # PydanticGraphWorkflow（GenerationWorkflowの実装）
│   ├── state.py                        # GenerationState, WorkflowDeps, RevisionReason
│   ├── regeneration.py                 # Regenerator（部分再生成: 対象の文章・画像だけ作り直す）
│   ├── nodes.py                        # Research / Plan / Compose（記事 ∥ 挿絵）/ Review / Revise / Typeset
│   └── job_runner.py                   # JobRunner（JobLauncherの実装: asyncioタスク管理）
├── typesetting/                        # 組版（Jinja2 + Playwright）
│   ├── playwright_typesetter.py        # PlaywrightTypesetter
│   ├── browser_pool.py                 # 常駐ブラウザの起動・終了（同梱Chromium → Edge → Chrome）
│   ├── template_renderer.py            # Jinja2で固定テンプレートを描画（AIによる創作の表記を固定）
│   ├── page_router.py                  # ページ内リクエストのローカル応答と遮断（純粋関数）
│   ├── layout_probe.js                 # はみ出し・重なりを計測するページ内スクリプト
│   ├── layout_probe.py                 # 計測結果 → LayoutReport（腐敗防止層）
│   ├── thumbnail.py                    # Pillowでサムネイル作成
│   ├── default_backgrounds.py          # 既定の背景（和紙・木板）の決定的な生成
│   ├── templates/
│   │   ├── base.html.j2                # 共通の骨組み（紙面・枠・AIによる創作の表記）
│   │   ├── base.css
│   │   ├── kawaraban.html.j2
│   │   ├── kawaraban.css
│   │   ├── tatefuda.html.j2
│   │   ├── tatefuda.css
│   │   └── backgrounds/                # テンプレート既定の背景（kawaraban.png・tatefuda.png）
│   └── fonts/                          # 同梱フォント（NotoSerifJP-VF.ttf）とライセンス文書
├── calendar/
│   ├── table_japanese_calendar.py      # TableJapaneseCalendar（JapaneseCalendarの実装）・Era・元号表の読み込み
│   └── data/
│       └── eras.json                   # 元号表（出典をメタデータに記録）
└── clock.py                            # SystemClock
```

**命名規則**:
- 実装クラスのファイル名は `{方式}_{役割}.py`（例: `sqlite_work_repository.py`、`openai_reporter.py`、`playwright_typesetter.py`）。
- プロンプトは `prompts/{役割}/v{番号}.md`。内容を変えたら番号を上げ、古いファイルは消さない（過去の作品の生成設定から参照されるため）。

### 2.4 src/kawaraban_maker/presentation/（プレゼンテーション層）

**役割**: HTTPの入力受付・形式検証・レスポンス変換と、アプリの起動処理（依存性の組み立て）。

**依存関係**:
- 依存可能: `application`、FastAPI・Pydantic
- 依存禁止: `domain` のエンティティの直接操作。例外として `bootstrap/` だけは `infrastructure` の実装クラスを生成してよい（Composition Root）

**構造**:
```
presentation/
├── api/
│   ├── app.py                          # create_app(AppOptions, services, lifespan)（FastAPI生成・Host制限）。infrastructureをimportしない
│   ├── services.py                     # GenerationServices・WorkServices（APIが使うユースケースの組。app.state.services / work_services）
│   ├── error_handlers.py               # 例外 → 共通エラー形式
│   ├── frontend.py                     # frontend/dist の静的配信とSPAのフォールバック
│   ├── routers/
│   │   ├── health.py                   # /api/health
│   │   ├── generation_jobs.py          # /api/generation-jobs
│   │   ├── works.py                    # /api/works
│   │   ├── regenerations.py            # /api/works/{id}/versions/{n}/regenerations
│   │   ├── edits.py                    # /api/works/{id}/versions/{n}/edits
│   │   └── assets.py                   # /api/assets
│   └── schemas/                        # リクエスト・レスポンスのPydanticモデル
│       ├── generation_job_schemas.py
│       ├── work_schemas.py
│       ├── health_schemas.py
│       └── error_schemas.py
├── bootstrap/
│   ├── agents.py                       # AIエージェントの組み立て（フェイク / OpenAI / 未設定）とモデル名・プロンプト版の記録
│   └── container.py                    # 設定・ログを用意し、実装を生成してアプリを組み立てる（uvicornのアプリファクトリ）
└── cli.py                              # `kawaraban` コマンド（uvicornを127.0.0.1で起動）
```

---

## 3. tests/（バックエンドのテスト）

```
tests/
├── conftest.py                         # 共通フィクスチャ（固定時刻・一時データディレクトリ）
├── fakes/                              # テスト用の実装（本番コードに含めない）
│   ├── in_memory_work_repository.py
│   ├── in_memory_generation_job_repository.py
│   ├── in_memory_asset_store.py
│   ├── images.py                       # テスト用のPNG（a_png()）
│   ├── fake_clock.py                   # 固定の時刻
│   ├── fake_job_launcher.py            # 起動したジョブIDを記録する
│   ├── fake_workflow.py                # 決まった下書きを返すワークフロー
│   ├── fake_typesetter.py              # ブラウザを使わない組版（収まらない要素を指定できる）
│   ├── fake_japanese_calendar.py
│   └── builders.py                     # テストデータのビルダー（a_work(), a_research() 等）
├── unit/                               # src/kawaraban_maker/ と同じ構造
│   ├── domain/
│   │   ├── models/
│   │   │   ├── shared/test_event_query.py
│   │   │   ├── work/test_work.py
│   │   │   ├── work/test_historical_date.py
│   │   │   └── generation_job/test_generation_job.py
│   │   └── services/test_issue_date_notation.py
│   ├── application/
│   │   └── usecases/test_start_new_work_generation.py
│   └── infrastructure/
│       ├── ai/mappers/test_research_mapper.py
│       └── calendar/test_table_japanese_calendar.py
├── integration/                        # シナリオ単位
│   ├── persistence/test_sqlite_work_repository.py   # 契約テストを SQLite 実装で通す
│   ├── persistence/test_migrator.py
│   ├── persistence/test_backup.py
│   ├── assets/test_local_asset_store.py
│   ├── api/test_generation_jobs_api.py
│   ├── api/test_works_api.py
│   ├── conftest.py                     # browser_pool（ブラウザを起動。使えなければスキップ）
│   ├── workflow/test_generation_end_to_end.py  # @pytest.mark.typesetting（フェイクAI + ブラウザで新規生成）
│   └── typesetting/                    # @pytest.mark.typesetting
│       ├── test_browser_pool.py
│       └── test_playwright_typesetter.py
└── ai_eval/                            # @pytest.mark.ai_eval（手動実行・有料API）
    ├── cases/                          # 評価データ（期待事実・禁止情報）
    │   ├── kurofune.toml
    │   └── ...
    └── test_generation_quality.py
```

**命名規則**:
- ユニットテスト: `test_{テスト対象ファイル名}.py`（例: `domain/models/work/work.py` → `tests/unit/domain/models/work/test_work.py`）
- 統合テスト: `test_{シナリオ}.py`
- テスト関数名は日本語で振る舞いを記述する（`.claude/guides/tdd.md`）。例: `test_根拠資料のない史実の記述は作れない`

**マーカー**（`pyproject.toml` に登録する）:

| マーカー | 意味 | 既定の実行 |
| --- | --- | --- |
| `typesetting` | Playwright（Chromium）を使う | 実行する（Chromium未導入ならスキップ） |
| `ai_eval` | 有料のOpenAI APIを使う品質評価 | 実行しない（`-m ai_eval` で明示実行） |

---

## 4. frontend/（フロントエンド）

React / TypeScript / Vite の独立したnpmプロジェクト。バックエンドとはREST APIだけで連携する。

```
frontend/
├── package.json
├── package-lock.json
├── tsconfig.json
├── vite.config.ts                      # 開発時の /api プロキシ（127.0.0.1:8000）
├── index.html
├── src/
│   ├── main.tsx
│   ├── App.tsx                         # ルーティング定義
│   ├── api/
│   │   ├── client.ts                   # fetchラッパー・共通エラー処理（ApiError）
│   │   ├── schema.d.ts                 # OpenAPIから生成した型（手動編集禁止）
│   │   ├── generationJobs.ts           # ジョブAPI
│   │   └── works.ts                    # 作品API
│   ├── pages/                          # 画面（UI-01〜UI-04）
│   │   ├── NewWorkPage.tsx             # UI-01 新規生成画面
│   │   ├── WorkVersionPage.tsx         # UI-02 生成結果・編集画面
│   │   ├── CommentaryPage.tsx          # UI-03 歴史解説画面
│   │   └── WorkListPage.tsx            # UI-04 生成履歴画面
│   ├── components/                     # 画面部品（PascalCase）
│   │   ├── NewWorkForm.tsx             # 新規生成の入力フォーム
│   │   ├── GenerationProgress.tsx
│   │   ├── VersionSelector.tsx
│   │   ├── RegenerationPanel.tsx
│   │   ├── ManualEditForm.tsx
│   │   ├── ClaimList.tsx
│   │   ├── SourceList.tsx
│   │   └── WorkCard.tsx
│   ├── hooks/                          # useGenerationJob（ポーリング）、useWorkVersion
│   ├── labels/                         # 工程名・媒体名・由来などの表示用日本語ラベル（jobSteps.ts, mediums.ts, versionOrigins.ts）
│   └── styles/
├── tests/                              # Vitest + Testing Library（*.test.tsx）
└── e2e/                                # Playwright Test（*.spec.ts、フェイクAIモードで実行）
```

**命名規則**:
- コンポーネント・ページ: PascalCase（`WorkVersionPage.tsx`）
- フック: `use` + PascalCase（`useGenerationJob.ts`）
- それ以外のモジュール: camelCase（`generationJobs.ts`）
- ビルド成果物は `frontend/dist/`（Git管理外）。本番起動時にFastAPIが配信する。

---

## 5. その他のディレクトリ

### 5.1 config/（アプリケーション設定）

```
config/
├── default.toml        # 役割ごとのモデル名、プロンプトのバージョン、考証のしきい値、
│                       # 自動修正の上限、キャンバスサイズ、タイムアウト
└── pricing.toml        # モデルごとの単価（概算費用の計算用・手動更新）
```

- APIキーなどの秘密情報は `config/` に書かず、`.env`（Git管理外）に置く。キー名の見本は `.env.example` に書く。
- プロジェクト定義・ツール設定は `pyproject.toml` に集約する。

### 5.2 data/（実行時データ・Git管理外）

```
data/
├── kawaraban.sqlite3   # 作品・バージョン・生成ジョブ
├── assets/             # 画像素材（asset_idの先頭2文字でサブディレクトリを分ける）
│   └── 3f/3f0c....png
├── backups/            # DBバックアップ（最新7世代）
└── logs/               # アプリケーションログ
```

保存先は環境変数 `KAWARABAN_DATA_DIR` で変更できる。テストでは一時ディレクトリを使う。

### 5.3 docs/（永続ドキュメント）

| ファイル | 内容 |
| --- | --- |
| `product-requirements.md` | プロダクト要求定義書 |
| `product-requirements.html` | PRDの閲覧用HTML（mdが正。PRD更新時に作り直す） |
| `functional-design.md` | 機能設計書 |
| `architecture.md` | 技術仕様書 |
| `repository-structure.md` | リポジトリ構造定義書（本書） |
| `development-guidelines.md` | 開発ガイドライン |
| `glossary.md` | ユビキタス言語定義 |
| `implementation-roadmap.md` | 実装ロードマップ |
| `ideas/` | 壁打ち・下書き |

### 5.4 tools/（開発支援ツール）

既存の `tools/dashboard`（プロジェクト状況ダッシュボード）を置く。uvワークスペースのメンバーで、アプリ本体とは独立したパッケージとする。

### 5.5 .steering/（作業単位のドキュメント）

```
.steering/
└── [YYYYMMDD]-[task-name]/
    ├── requirements.md      # 今回の作業の要求内容
    ├── design.md            # 変更内容の設計（ドメインモデル・レイヤー配置を含む）
    └── tasklist.md          # タスクリスト
```

命名規則: `20261219-add-domain-work-aggregate` 形式。Git管理外（`.gitignore` 設定済み）。

### 5.6 .claude/（Claude Code設定）

```
.claude/
├── commands/                # スラッシュコマンド（/setup-project, /add-feature, /review-docs）
├── skills/                  # ドキュメント作成・ステアリング等のスキル
├── guides/                  # DDD・TDDガイド
└── agents/                  # サブエージェント定義
```

---

## 6. ファイル配置規則

### 6.1 ソースファイル

| ファイル種別 | 配置先 | 命名規則 | 例 |
| --- | --- | --- | --- |
| エンティティ・集約ルート | `domain/models/{集約}/` | 用語の英語名をsnake_case | `work.py`（`Work`） |
| 値オブジェクト | `domain/models/{集約}/` または `shared/` | 同上 | `historical_date.py`（`HistoricalDate`） |
| ドメインサービス | `domain/services/` | 役割名 | `issue_date_notation.py` |
| リポジトリIF | `domain/repositories/` | `{集約}_repository.py` | `work_repository.py` |
| ユースケース | `application/usecases/` | 動詞 + 目的語 | `start_text_regeneration.py` |
| ポート | `application/ports/` | 役割名 | `reporter.py` |
| リポジトリ実装 | `infrastructure/persistence/` | `sqlite_{集約}_repository.py` | `sqlite_work_repository.py` |
| AIエージェント | `infrastructure/ai/agents/` | `openai_{役割}.py` | `openai_reporter.py` |
| AIの出力スキーマ | `infrastructure/ai/schemas/` | `{役割}_output.py` | `reporter_output.py` |
| APIルーター | `presentation/api/routers/` | リソース名の複数形 | `works.py` |
| APIスキーマ | `presentation/api/schemas/` | `{リソース}_schemas.py` | `work_schemas.py` |
| DBマイグレーション | `infrastructure/persistence/migrations/` | `{4桁の番号}_{内容}.sql` | `0002_add_checkpoints.sql` |
| 組版テンプレート | `infrastructure/typesetting/templates/` | `{媒体}.html.j2` / `{媒体}.css` | `tatefuda.html.j2` |

### 6.2 テストファイル

| テスト種別 | 配置先 | 命名規則 | 例 |
| --- | --- | --- | --- |
| ユニットテスト | `tests/unit/`（srcと同じパス構造） | `test_{対象}.py` | `tests/unit/domain/models/work/test_work.py` |
| 統合テスト | `tests/integration/{分類}/` | `test_{シナリオ}.py` | `tests/integration/api/test_works_api.py` |
| AI品質評価 | `tests/ai_eval/` | `test_{観点}.py`、評価データは `cases/*.toml` | `cases/apollo11.toml` |
| フロントエンド単体 | `frontend/tests/` | `{対象}.test.tsx` | `GenerationProgress.test.tsx` |
| E2E | `frontend/e2e/` | `{シナリオ}.spec.ts` | `generate-and-download.spec.ts` |

### 6.3 設定ファイル

| ファイル種別 | 配置先 | 命名規則 |
| --- | --- | --- |
| プロジェクト定義 | プロジェクトルート | `pyproject.toml`（`[project]`） |
| ツール設定 | プロジェクトルート | `pyproject.toml`（`[tool.ruff]`、`[tool.mypy]`、`[tool.pytest.ini_options]`、`[tool.importlinter]`、`[tool.coverage]`） |
| 依存関係ロック | プロジェクトルート / `frontend/` | `uv.lock` / `package-lock.json`（自動生成・手動編集禁止） |
| アプリ設定 | `config/` | `default.toml`、`pricing.toml` |
| 秘密情報 | プロジェクトルート | `.env`（Git管理外）、見本は `.env.example` |

---

## 7. 命名規則

### 7.1 ディレクトリ名

- **レイヤー**: `domain/`、`application/`、`infrastructure/`、`presentation/`
- **レイヤー内の格納ディレクトリ**: 複数形のsnake_case（`models/`、`services/`、`repositories/`、`usecases/`、`ports/`）
- **集約のサブパッケージ**: 集約ルートの英語名のsnake_case（`work/`、`generation_job/`）
- **技術ごとのサブパッケージ**（infrastructure）: 技術・役割の名前（`persistence/`、`ai/`、`typesetting/`、`workflow/`）

### 7.2 ファイル名・クラス名

- モジュールはsnake_case、クラスはPascalCaseで、`docs/glossary.md` の英語名に一致させる。
- 用語集にない概念を導入する場合は、先に `docs/glossary.md` に追加する（DDDガイド）。
- 定数は UPPER_SNAKE_CASE（例: `MAX_LOG_BYTES`）。

---

## 8. 依存関係のルール

### 8.1 レイヤー間の依存

```
presentation（プレゼンテーション層）
    ↓ (OK)
application（アプリケーション層）
    ↓ (OK)                ↑ (OK: ports / dto のみ)
domain（ドメイン層）★中心  ←  infrastructure（インフラ層）
```

**禁止される依存**:
- domain → application / infrastructure / presentation（❌ 標準ライブラリのみ）
- application → infrastructure / presentation（❌）
- infrastructure → presentation（❌）
- infrastructure → application.usecases（❌ ポートとDTO以外は不可）
- presentation → infrastructure（❌ ただし `presentation/bootstrap/` は実装クラスの生成のために可）

これらはimport-linter（`uv run lint-imports`）で自動検査する（`docs/architecture.md` 3.2節）。

> **DDDガイドとの差分**: AI・組版のポートをapplication層に置くため、infrastructure層からapplication層の `ports` / `dto` への依存を許可している。

### 8.2 集約間の依存

- `domain/models/work/` と `domain/models/generation_job/` は互いにimportしない。共通の値オブジェクトは `domain/models/shared/` に置く。
- 生成ジョブは作品をIDでのみ参照する。

### 8.3 循環依存の禁止

- モジュール間の循環importを禁止する。型ヒントのためだけに必要な場合は `typing.TYPE_CHECKING` を使う前に、共通の値オブジェクトを `shared/` へ移すことを検討する。

---

## 9. スケーリング戦略

### 9.1 機能の追加

| 規模 | 配置方針 | 例 |
| --- | --- | --- |
| 小規模 | 既存ファイル・ディレクトリに追加 | `ElementKind` に構成要素を追加 |
| 中規模 | 集約・役割ごとのサブパッケージを追加 | 新しい媒体のテンプレート一式 |
| 大規模 | 新しい集約・境界づけられたコンテキストとして分離を検討 | 続報・複数視点の記事比較（スコープ外） |

### 9.2 ファイルサイズの管理

- 1ファイル: 300行以下を推奨
- 300〜500行: リファクタリングを検討
- 500行以上: 分割する
- 特に `workflow/nodes.py` と `persistence/sqlite_work_repository.py` は大きくなりやすいため、工程ごと・テーブルごとに分割する。

---

## 10. 除外設定

### 10.1 .gitignore

既存の設定に加え、次を追加する。

```
# 実行時データ
data/

# フロントエンドのビルド成果物（既存の dist/ で除外済み）

# mypy
.mypy_cache/

# Playwright Test の結果
frontend/test-results/
frontend/playwright-report/
```

既存の設定で除外済みのもの: `.venv/`、`__pycache__/`、`.pytest_cache/`、`.ruff_cache/`、`.env`、`node_modules/`、`dist/`、`.steering/*`、`*.log`、`.coverage`、`htmlcov/`

### 10.2 ツールの除外設定（pyproject.toml）

- `[tool.ruff]` の `exclude`: `.venv/`、`.steering/`、`frontend/`、`data/`
- `[tool.mypy]` の `exclude`: `.venv/`、`.steering/`、`tests/ai_eval/cases/`
- `[tool.pytest.ini_options]` の `testpaths`: `["tests", "tools/dashboard/tests"]`
- `[tool.coverage.run]` の `source`: `src/kawaraban_maker`（既存の `tools/dashboard/src` と併記）
