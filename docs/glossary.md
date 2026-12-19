# プロジェクト用語集 (Glossary)

## 概要

時空報知堂で使う用語（ユビキタス言語）を定義する。**ここで定めた英語名を、クラス名・メソッド名・変数名・テスト名・APIの値にそのまま使う。** 用語集にない概念をコードに導入するときは、先に本書へ追加する（`.claude/guides/ddd.md`）。

**更新日**: 2026-12-19

**源泉**: `docs/product-requirements.md` 第4章、`docs/functional-design.md` 第3章

**読み方**:
- 「種別」はDDD上の分類（エンティティ / 値オブジェクト / 列挙型 / ドメインサービス / 概念）
- 「コード」は主な定義場所（`src/kawaraban_maker/` からの相対パス）

---

## 1. ドメイン用語

### 1.1 作品と媒体

| 用語 | 英語名 | 種別 | 定義 | コード |
| --- | --- | --- | --- | --- |
| 作品 | `Work` | エンティティ（集約ルート） | 一つの出来事を題材に生成した瓦版または立て札。複数のバージョンを持つ | `domain/models/work/work.py` |
| バージョン | `Version` | エンティティ | 作品の文章・画像・発行元・発行日・歴史調査・考証結果・生成設定を保存した、ある編集時点の状態。保存後は変更しない | `domain/models/work/version.py` |
| バージョン番号 | `number` | 属性 | 作品内で1から振る連番 | 同上 |
| 元バージョン | `parent_number` | 属性 | 新しいバージョンの元になったバージョンの番号。初回生成は持たない | 同上 |
| バージョンの由来 | `VersionOrigin` | 値オブジェクト | そのバージョンが新規生成・部分再生成・手動編集・画像差し替えのどれで作られたか | `domain/models/work/version_origin.py` |
| 媒体 | `Medium` | 列挙型 | 作品の形式。瓦版または立て札。PRDの「出力形式」と同じ意味 | `domain/models/shared/medium.py` |
| 瓦版 | `Medium.KAWARABAN` | 列挙値 | 庶民向けの報道を想定した、和紙・木版画風の創作物。挿絵を持つ | 同上 |
| 立て札 | `Medium.TATEFUDA` | 列挙値 | 公的な告知を想定した、木製の高札風の創作物。実際の布告の再現を保証しない。原則として挿絵を持たない | 同上 |
| 媒体仕様 | `MediumSpec` | 値オブジェクト | 媒体ごとの構成要素と文字数の目安 | 同上 |
| 構成要素 | `ElementKind` | 列挙型 | 作品を組み立てる部品。表題・見出し・本文・発行元・発行日・背景・挿絵 | 同上 |
| 表題 | `ElementKind.TITLE` / `Article.title` | 構成要素 | 作品の題（例:「異国船来航」） | `domain/models/work/article.py` |
| 見出し | `ElementKind.HEADLINE` / `Article.headline` | 構成要素 | 瓦版の記事の要約見出し。立て札にはない | 同上 |
| 本文 | `ElementKind.BODY` / `Article.body` | 構成要素 | 記事の本体。立て札では「告知内容」と表示するが、コード上は同じ `body` | 同上 |
| 記事 | `Article` | 値オブジェクト | 表題・見出し・本文のまとまり | 同上 |
| 発行元 | `Publisher` | 値オブジェクト | 作品上に表示する発行者名。初期値は「時空報知堂」 | `domain/models/shared/publisher.py` |
| 背景 | `ElementKind.BACKGROUND` | 構成要素 | 和紙・木板などの地の画像。テンプレート既定の背景またはAI生成 | `domain/models/work/image_asset.py` |
| 挿絵 | `ElementKind.ILLUSTRATION` | 構成要素 | 瓦版の木版画風の絵。文字を含めない | 同上 |
| 完成画像 | `AssetKind.COMPOSITE` | 列挙値 | 組版で文字と画像を合成したPNG。画面のプレビューとダウンロードに使う | 同上 |
| 画像素材 | `ImageAsset` | 値オブジェクト | 背景・挿絵・完成画像・サムネイルのファイル参照。一度保存したら変更しない | 同上 |
| 画像素材セット | `ImageAssetSet` | 値オブジェクト | 1つのバージョンが使う画像素材一式 | 同上 |
| AIによる創作の表記 | — | 概念 | 作品上に必ず入れる「AIによる創作」の文言（FR-210）。テンプレートに固定 | `infrastructure/typesetting/templates/` |

### 1.2 歴史と日付

| 用語 | 英語名 | 種別 | 定義 | コード |
| --- | --- | --- | --- | --- |
| 出来事 | — | 概念 | ユーザーが題材として入力した、歴史上の事件・発明・社会的な変化など | — |
| 出来事名 | `EventQuery` | 値オブジェクト | ユーザーが入力した出来事の文字列（1〜200文字） | `domain/models/shared/event_query.py` |
| 正式名称 | `official_name` | 属性 | 歴史調査で特定した出来事の名称（例: 入力「黒船来航」→「ペリー来航」） | `domain/models/work/historical_research.py` |
| 歴史調査 | `HistoricalResearch` | 値オブジェクト | 出来事の正式名称・報道時点・発生場所・概要・時代背景・不確実性・参考資料・記述の分類をまとめた調査結果 | 同上 |
| 報道時点 | `ReportingPoint` | 値オブジェクト | 記事に含めてよい情報の範囲を決める時点と地点。代表日・報道地点・選定理由からなる | 同上 |
| 代表日 | `ReportingPoint.date` | 属性 | 曖昧・長期間の出来事について、AIが選んだ代表的な発生日 | 同上 |
| 報道地点 | `ReportingPoint.place` | 属性 | 記事を報じる想定の場所。原則として出来事の発生地周辺 | 同上 |
| 発行日 | `IssueDate` | 値オブジェクト | 作品上に表示する日付。内部の基準日と作品上の暦文字列を分けて持つ | `domain/models/work/issue_date.py` |
| 歴史上の日付 | `HistoricalDate` | 値オブジェクト | 精度付きの日付。紀元前は負の年。0年は存在しない | `domain/models/work/historical_date.py` |
| 日付の精度 | `DatePrecision` | 列挙型 | 日・月・年・年頃（`CIRCA_YEAR`）のどこまで分かっているか | 同上 |
| 和暦 | `WarekiDate` | 値オブジェクト | 元号・元号の年・月・日で表した日付。1872年以前の月日は旧暦 | 同上 |
| 和暦変換 | `JapaneseCalendar` | ドメインサービス（IF） | 歴史上の日付に当たりうる和暦の元号と年の候補を求める。改元の年・南北朝・旧暦の年の境目では複数、大宝より前は空。実装は元号表を持つ `TableJapaneseCalendar` | `domain/services/japanese_calendar.py` |
| 元号表 | `Era` / `eras.json` | 値オブジェクト（データ） | 元号名・元年の西暦年（旧暦の年）・開始日（先発グレゴリオ暦）・系統（南朝・北朝）の一覧。出典をメタデータに記録する | `infrastructure/calendar/` |
| 旧暦の年の境目 | — | 概念 | 1872年以前の1月21日〜3月2日（先発グレゴリオ暦）。旧暦の正月がこの間にあるため、前年と当年のどちらの旧暦の年か決まらない | `infrastructure/calendar/table_japanese_calendar.py` |
| 発行日の表記 | `IssueDateNotation` | ドメインサービス | 和暦・西暦・紀元前・漢数字の規則で、発行日の暦文字列を決める | `domain/services/issue_date_notation.py` |
| 発行日の表記結果 | `IssueDateNotationResult` | 値オブジェクト | 発行日の表記の結果。発行日と表記の理由からなる | 同上 |
| 表記の理由 | `IssueDateNotationResult.note` | 属性 | 和暦で表記できなかった・資料の和暦を採用しなかった・旧暦の月日を省いた理由。歴史調査の不確実性に追記する | 同上 |
| 後世の情報 | `LaterDevelopment` | 値オブジェクト | 報道時点より後に起きたこと・後世の評価。作品本体には含めず、歴史解説にだけ表示する | `domain/models/work/historical_research.py` |
| 不確実性 | `uncertainties` | 属性 | 日付・場所・史料について確定できない点の説明 | 同上 |
| 歴史解説 | `HistoricalCommentary` | 概念（画面・読み取りモデル） | 作品の外で、歴史調査・参考資料・史実と創作の区別を説明するもの（UI-03） | `application/dto/views.py` |

#### 報道時点と発行日の違い

| | 報道時点（`ReportingPoint`） | 発行日（`IssueDate`） |
| --- | --- | --- |
| 役割 | 記事に含めてよい情報の範囲を決める | 作品上に表示する日付 |
| 決める人 | 歴史調査エージェント（代表日の選定） | 初期は報道時点から自動で決める。手動編集で表記だけ変更できる |
| 表示 | 歴史解説画面（西暦併記可） | 作品本体（和暦で表現できれば和暦のみ） |

### 1.3 史実と創作

| 用語 | 英語名 | 種別 | 定義 | コード |
| --- | --- | --- | --- | --- |
| 記述 | `Claim` | 値オブジェクト | 記事中の一つの記述と、その分類・根拠資料・注記 | `domain/models/work/claim.py` |
| 記述の分類 | `ClaimKind` | 列挙型 | 史実・推察・創作 | 同上 |
| 史実 | `ClaimKind.FACT` | 列挙値 | 取得した参考資料が裏付ける事実。**根拠資料が1件以上必要** | 同上 |
| 推察 | `ClaimKind.INFERENCE` | 列挙値 | 史実や時代背景から推測できるが、確定的とはいえない情報 | 同上 |
| 創作 | `ClaimKind.FICTION` | 列挙値 | AIまたはユーザーによる脚色、文章表現、架空の布告、挿絵など | 同上 |
| 参考資料 | `Source` | 値オブジェクト | Web検索で実際に取得した資料。資料名・取得元・URL・取得日時・根拠となる抜粋を持つ | `domain/models/work/source.py` |
| 根拠資料 | `Claim.source_ids` | 属性 | 記述を裏付ける参考資料のID | `domain/models/work/claim.py` |

### 1.4 生成と編集

| 用語 | 英語名 | 種別 | 定義 | コード |
| --- | --- | --- | --- | --- |
| 生成ジョブ | `GenerationJob` | エンティティ（集約ルート） | 新規生成または部分再生成の1回の実行。状態・工程・自動修正の回数・失敗理由・利用量を持つ | `domain/models/generation_job/generation_job.py` |
| 新規生成 | `JobKind.NEW_WORK` | 列挙値 | 出来事・発行元・媒体から作品を作る生成（F-01） | `domain/models/generation_job/job_status.py` |
| 部分再生成 | `JobKind.TEXT_REGENERATION` / `IMAGE_REGENERATION` | 列挙値 | 指定した構成要素だけを追加指示にしたがってAIで作り直す操作。結果は新しいバージョンになる | 同上 |
| 追加指示 | `additional_instruction` / `instruction` | 属性 | 部分再生成時にユーザーが与える指示（例:「もっと驚きを込めて」） | `domain/models/shared/generation_settings.py` |
| 手動編集 | `VersionOriginKind.MANUAL_EDIT` | 列挙値 | AIを使わず、ユーザーが見出し・本文・発行元・発行日の表記を書き換えること。結果は新しいバージョンになる | `domain/models/work/version_origin.py` |
| 画像の差し替え | `VersionOriginKind.IMAGE_REPLACEMENT` | 列挙値 | 背景・挿絵をローカル画像に置き換えること（P1） | 同上 |
| 生成設定 | `GenerationSettings` | 値オブジェクト | 出来事名・媒体・発行元・追加指示・使用モデル・プロンプトのバージョン | `domain/models/shared/generation_settings.py` |
| バージョンの下書き | `VersionDraft` | 値オブジェクト | 保存前の新しいバージョンの中身（番号と保存日時以外） | `domain/models/work/version_draft.py` |
| 構成要素の変更内容 | `ElementChanges` | 値オブジェクト | 部分再生成・手動編集で差し替える構成要素と新しい値。対象外の構成要素は元バージョンから引き継ぐ | `domain/models/work/version_draft.py` |
| 要組版 | `VersionDraft.needs_rendering` | 概念 | 文章・画像を差し替えた下書きが、まだ完成画像・サムネイルを組版し直していない状態。要組版の下書きは保存できない | `domain/models/work/version_draft.py` |
| 組版済みにする | `VersionDraft.with_rendered` | 操作 | 組版で作った新しい完成画像・サムネイルを下書きに設定し、要組版を解除する | `domain/models/work/version_draft.py` |
| 作品の復元 | `Work.reconstruct` | 操作 | 保存済みの作品とバージョンから集約を組み立て直す。不変条件を満たさないデータは拒否する | `domain/models/work/work.py` |
| 編集方針 | `EditorialPlan` | 値オブジェクト | 編集長エージェントが決める、採用する事実・伝え方・挿絵の構図方針 | `domain/models/generation_job/editorial_plan.py` |
| 工程 | `JobStep` | 列挙型 | 生成ジョブの処理段階（歴史調査・編集方針・記事執筆・画像生成・歴史考証・修正・組版・保存） | `domain/models/generation_job/job_status.py` |
| 失敗理由 | `FailureReason` | 値オブジェクト | 失敗した工程、利用者向けメッセージ、再試行の可否 | `domain/models/generation_job/failure_reason.py` |
| 利用量 | `UsageRecord` | 値オブジェクト | 工程ごとのモデル名・トークン数・画像枚数・概算費用 | `domain/models/generation_job/usage_record.py` |
| 単価表 | `PriceTable`・`ModelPrice` | 値オブジェクト | モデルごとの単価（100万トークンあたりの入出力・画像1枚あたり）。利用量から概算費用を求める。単価のないモデルは費用なし（`config/pricing.toml`、手動更新） | `domain/models/generation_job/model_price.py` |
| 調査結果の受け入れルール | `ResearchSufficiencyPolicy` | ドメインサービス | 出来事を特定できなければ特定不能、確認できた参考資料が1件未満なら資料不足として扱うルール（FR-010, TBD-05） | `domain/services/research_sufficiency_policy.py` |
| 検索結果 | `SearchHit` | 値オブジェクト（infrastructure） | Web検索で実際に取得した資料のURL・タイトル・抜粋。参考資料（`Source`）にできるのはこれだけ（FR-107） | `infrastructure/ai/web_search.py` |
| 画像生成指示の必須文言 | `ImagePromptPolicy` | ドメインサービス | 画像生成指示に「江戸時代の木版画風」「文字・記号・印章を描かない」を必ず含める。足りなければ末尾に補う（FR-201, FR-209） | `domain/services/image_prompt_policy.py` |
| 同時生成ポリシー | `GenerationConcurrencyPolicy` | ドメインサービス | 同時に実行できる生成は1件というルール | `domain/services/generation_concurrency_policy.py` |
| キャンセル | `request_cancel` | 操作 | 実行中のジョブの中止を要求すること（P1）。発生済みのAPI利用料は取り消せない | `domain/models/generation_job/generation_job.py` |
| 再試行 | `RetryGenerationJob` | ユースケース | 失敗したジョブを、可能な範囲で途中成果物を再利用して再実行すること（P1） | `application/usecases/retry_generation_job.py` |

### 1.5 歴史考証と品質

| 用語 | 英語名 | 種別 | 定義 | コード |
| --- | --- | --- | --- | --- |
| 歴史考証 | `HistoricalReviewer`（担当） / `JobStep.REVIEWING`（工程） | 概念 | 記事と挿絵を参考資料と照合し、史実・時系列・媒体・文体などを評価すること | `application/ports/historical_reviewer.py` |
| 考証結果 | `ReviewResult` | 値オブジェクト | 必須項目の合否、改善評価項目の点数、指摘内容 | `domain/models/shared/review_result.py` |
| 品質項目 | `QualityItem` | 列挙型 | PRDの品質評価項目（QA-11〜QA-18） | 同上 |
| 必須項目 | `QualityItem.is_mandatory` | 概念 | QA-11〜QA-14。一つでも不合格なら、改善評価の点数で補わない | 同上 |
| 改善評価項目 | — | 概念 | QA-15〜QA-18。点数（0〜100）で評価し、平均がしきい値以上で合格 | 同上 |
| 指摘 | `Finding` | 値オブジェクト | 考証で見つかった問題。品質項目・対象の構成要素・内容・修正可能か | 同上 |
| 判定 | `ReviewVerdict` | 列挙型 | 合格（`PASS`）・要修正（`NEEDS_REVISION`）・修正不能（`UNFIXABLE`） | 同上 |
| 次の動作 | `NextAction` | 列挙型 | 考証後に組版へ進む・修正する・失敗する、のいずれか | `domain/models/generation_job/generation_job.py` |
| 自動修正 | `JobStep.REVISING` / `revision_count` | 概念 | 考証の指摘箇所だけをAIで再生成して再評価すること。初回生成に加えて最大3回（設定 `generation.max_revisions` で変更可能） | 同上 |

> **注意**: 「自動修正（`revision_count`）」と「バージョン（`Version`）」は別物。自動修正は1回の生成ジョブの中で行う作り直しで、バージョンは保存された作品の状態。自動修正の途中の成果物はバージョンにならない。

### 1.6 組版

| 用語 | 英語名 | 種別 | 定義 | コード |
| --- | --- | --- | --- | --- |
| 組版 | `Typesetter`（担当） / `JobStep.TYPESETTING`（工程） | 概念 | 固定テンプレートに文字と画像を配置し、完成画像（PNG）を作る処理 | `application/ports/typesetter.py` |
| 固定テンプレート | — | 概念（技術） | 媒体ごとに1つ用意するHTML/CSSの版面。利用者はレイアウトを変更できない | `infrastructure/typesetting/templates/` |
| 組版の検査結果 | `LayoutReport` | 値オブジェクト | 文字のはみ出し・重なり、適用した文字サイズの倍率、解像度 | `domain/models/work/layout_report.py` |
| はみ出し | `overflowing_elements` | 属性 | 構成要素の文字が枠に収まらない状態 | 同上 |
| 文字サイズ調整 | `FontScalePolicy` | ドメインサービス | はみ出した要素の文字サイズを下限（既定の0.8倍）まで下げ、それでも収まらなければ短縮を依頼する規則 | `domain/services/font_scale_policy.py` |

---

## 2. 画面

| 画面ID | 画面名 | 英語名（ページ） | URL |
| --- | --- | --- | --- |
| UI-01 | 新規生成画面 | `NewWorkPage` | `/` |
| UI-02 | 生成結果・編集画面 | `WorkVersionPage` | `/works/:workId/versions/:number` |
| UI-03 | 歴史解説画面 | `CommentaryPage` | `/works/:workId/versions/:number/commentary` |
| UI-04 | 生成履歴画面 | `WorkListPage` | `/works` |

---

## 3. ステータス・状態

### 3.1 生成ジョブの状態（`JobStatus`）

| ステータス | 値 | 意味 | 遷移条件 | 次の状態 |
| --- | --- | --- | --- | --- |
| 受付済み | `queued` | ジョブを作成し、実行を待っている | `start` | 実行中 / 失敗（起動失敗） |
| 実行中 | `running` | 工程を実行している | 保存完了 / 失敗 / キャンセル要求 | 完了 / 失敗 / キャンセル要求済み |
| キャンセル要求済み | `cancel_requested` | キャンセルを受け付け、工程の区切りで止まるのを待っている（P1） | 工程の区切りに到達 / 停止前に失敗 | キャンセル済み / 失敗 |
| 完了 | `succeeded` | バージョンを保存した | — | （終了） |
| 失敗 | `failed` | 失敗理由を記録して終了した。作品は保存していない | — | （終了） |
| キャンセル済み | `cancelled` | キャンセルで終了した。作品は保存していない（P1） | — | （終了） |

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: start
    queued --> failed: 起動失敗
    running --> succeeded: 保存完了
    running --> failed: fail
    running --> cancel_requested: request_cancel
    cancel_requested --> cancelled: 工程の区切りで停止
    cancel_requested --> failed: 停止前に失敗
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
```

「進行中のジョブ」（`JobStatus.is_active`）は `queued`・`running`・`cancel_requested` を指す。同時生成ポリシーはこの件数で判断する。「実行中」は `running` だけを指し、進行中とは区別する。
「終了した」ジョブ（`JobStatus.is_finished`）は `succeeded`・`failed`・`cancelled` を指す。終了したジョブの状態・工程・利用量は変更しない。

### 3.2 工程（`JobStep`）

| 工程 | 値 | 担当 | 画面の表示 |
| --- | --- | --- | --- |
| 歴史調査 | `researching` | 歴史調査エージェント | 歴史調査中 |
| 編集方針 | `planning` | 編集長エージェント | 編集方針を決定中 |
| 記事執筆 | `writing` | 記者エージェント | 記事を執筆中 |
| 画像生成 | `illustrating` | 絵師エージェント | 挿絵を描画中 |
| 歴史考証 | `reviewing` | 歴史考証エージェント | 歴史考証中 |
| 修正 | `revising` | 記者・絵師エージェント | 指摘箇所を修正中（n回目） |
| 組版 | `typesetting` | 組版処理（プログラム） | 組版中 |
| 保存 | `saving` | 保存処理（プログラム） | 保存中 |

---

## 4. AIエージェント（役割）

PRD 7.2節の仮採用案（TBD-02）。各役割はapplication層のポート（抽象クラス）として定義し、infrastructure層で実装する。

| 役割 | ポート（英語名） | 実装クラス | 主な責務 |
| --- | --- | --- | --- |
| 歴史調査エージェント | `HistoryResearcher` | `OpenAIHistoryResearcher` | 出来事の特定、代表日の決定、参考資料の取得、史実・不確実性の整理 |
| 編集長エージェント | `EditorInChief` | `OpenAIEditorInChief` | 媒体に合った伝え方、採用する事実、記事・画像の制作方針 |
| 記者エージェント | `Reporter` | `OpenAIReporter` | 表題・見出し・本文と記述の分類の生成、根拠の対応付け |
| 絵師エージェント | `Illustrator` | `OpenAIIllustrator` | 画像生成指示の作成、背景・挿絵の生成 |
| 歴史考証エージェント | `HistoricalReviewer` | `OpenAIHistoricalReviewer` | 史料との照合、時系列・記事・画像の矛盾の評価 |
| 組版処理 | `Typesetter` | `PlaywrightTypesetter` | テンプレートへの合成、PNG出力、レイアウト検査 |
| 生成ワークフロー | `GenerationWorkflow` | `PydanticGraphWorkflow` | 工程の遷移の制御 |
| フェイクAI | — | `infrastructure/ai/fake/` | 外部APIを呼ばずに固定の応答を返す実装。E2Eテスト・デモのリハーサル用 |

---

## 5. エラー・例外

| クラス名 | 層 | 発生条件 | 利用者への表示・対処 | HTTP / コード |
| --- | --- | --- | --- | --- |
| `DomainError` | domain | ビジネスルール違反の基底クラス | — | — |
| `VersionNotFoundError` | domain | 指定番号のバージョンが作品にない | 作品・バージョンを選び直す | 404 `NOT_FOUND` |
| `InvalidJobTransitionError` | domain | 許可されていないジョブの状態遷移 | 内部エラー（バグ） | 500 `INTERNAL_ERROR` |
| `GenerationAlreadyRunningError` | domain | 進行中のジョブがあるのに生成を始めた | 完了を待って再度実行する | 409 `GENERATION_ALREADY_RUNNING` |
| `ElementNotInMediumError` | domain | 媒体にない構成要素を指定した（立て札の挿絵など） | 構成要素を選び直す | 400 `INVALID_INPUT` |
| `EventNotIdentifiedError` | domain | 出来事を資料で特定できない（FR-010） | 名称を変えて再入力する（ジョブは再試行不可で失敗） | ジョブの失敗理由 |
| `InsufficientSourcesError` | domain | 最低限の裏付けとなる資料がない（TBD-05） | 題材を変える（ジョブは再試行不可で失敗） | ジョブの失敗理由 |
| `WorkNotFoundError` | application | 作品が存在しない | 履歴から選び直す | 404 `NOT_FOUND` |
| `JobNotFoundError` | application | 生成ジョブが存在しない | — | 404 `NOT_FOUND` |
| `LayoutOverflowError` | application | 手動編集の文章が枠に収まらない | 文章を短くする | 422 `LAYOUT_OVERFLOW` |
| `ExternalServiceError` | infrastructure | OpenAI APIの異常・タイムアウト・認証エラー | 再試行の可否を表示する | ジョブの失敗理由 |
| `ValueError` | domain（値オブジェクト） | 入力値の検証エラー（空の出来事など） | 入力を直す | 400 `INVALID_INPUT` |

---

## 6. 計算・アルゴリズム

### 6.1 考証結果の判定

**定義**: 必須項目の合否と改善評価項目の点数から、合格・要修正・修正不能を決める（PRD 10.2節、機能設計書5.3節）。

```
必須項目（QA-11〜14）に不合格あり:
    指摘がすべて修正可能 → NEEDS_REVISION
    修正不能な指摘あり   → UNFIXABLE
必須項目がすべて合格:
    改善評価項目の平均点 >= しきい値（初期値60） → PASS
    それ以外                                      → NEEDS_REVISION
```

**実装箇所**: `domain/models/shared/review_result.py`（`ReviewResult.verdict`）、`domain/models/generation_job/generation_job.py`（`decide_after_review`）

### 6.2 発行日の表記

**定義**: 和暦で表現できる日付は和暦のみ、不明な月日は補作しない（FR-105, FR-112、機能設計書5.2節）。

| 入力（基準日・精度） | 出力（表記） |
| --- | --- |
| 1853年7月8日（日）＋資料の和暦「嘉永6年6月3日」 | 嘉永六年六月三日 |
| 1853年（年）、資料の和暦なし | 嘉永六年 |
| 1969年7月20日（日） | 昭和四十四年七月二十日 |
| 紀元前2560年頃（年頃） | 紀元前二五六〇年頃 |
| 600年（年） | 西暦六〇〇年 |

**実装箇所**: `domain/services/issue_date_notation.py`

---

## 7. 技術用語

| 用語 | 定義 | 本プロジェクトでの用途 | 関連ドキュメント |
| --- | --- | --- | --- |
| FastAPI | Pythonの非同期Webフレームワーク | REST API（presentation層） | `docs/architecture.md` 1.2節 |
| React | UIライブラリ | 画面（UI-01〜UI-04）。`frontend/` | 同 1.3節 |
| PydanticAI | Pydanticで型付けしたAIエージェントのフレームワーク | 5役のAIエージェント（infrastructure層） | 同 5.3節 |
| Pydantic Graph | 型付きのグラフ（状態機械）でワークフローを書くライブラリ | 生成ワークフローの工程遷移 | 同 5.2節 |
| OpenAI API | OpenAIのLLM・Web検索・画像生成のAPI | AIサービス（確定方針で統一） | 同 5.3節 |
| Playwright | ブラウザ自動操作ライブラリ | 組版HTMLのPNG描画・レイアウト検査、E2Eテスト | 同 5.5節 |
| Jinja2 | Pythonのテンプレートエンジン | 組版用HTMLテンプレート（自動エスケープ）。画面構築には使わない | 同 5.5節 |
| SQLite | ファイル型の関係データベース | 作品・バージョン・生成ジョブの保存 | 同 6章 |
| uv | Pythonのパッケージ・環境管理ツール | 依存管理と実行（`uv run`） | 同 1.1節 |
| import-linter | Pythonのimport関係を検査するツール | レイヤーの依存方向の自動検査 | 同 3.2節 |
| TanStack Query | Reactのサーバー状態管理ライブラリ | API取得とジョブ進捗のポーリング | 同 1.3節 |
| `writing-mode: vertical-rl` | CSSの縦書き指定 | 瓦版・立て札の縦書き組版 | 同 5.5節 |
| write-once | 一度書き込んだら上書きしない保存方式 | 画像素材の保存（古いバージョンの素材を守る） | 同 6.6節 |
| WAL | SQLiteの先行書き込みログ方式 | 書き込み中の読み込みを妨げない | 同 6.4節 |

---

## 8. アーキテクチャ用語

| 用語 | 定義 | 本プロジェクトでの適用 |
| --- | --- | --- |
| 境界づけられたコンテキスト | モデルが一貫した意味を持つ範囲 | 単一の「作品制作コンテキスト」 |
| 集約 | 整合性を保つ単位。集約ルート経由でのみ変更する | 作品集約（`Work`）と生成ジョブ集約（`GenerationJob`）。互いにIDで参照 |
| リポジトリ | 集約の保存・取得のインターフェース | `WorkRepository`、`GenerationJobRepository`、`AssetStore`（domain層にIF） |
| ポート | 外部サービスを抽象化したインターフェース | AIエージェント・組版・ワークフロー・読み取りクエリ・時刻（application層） |
| 腐敗防止層 | 外部の概念をドメインに持ち込まないための変換層 | `infrastructure/ai/mappers/`（AI出力→値オブジェクト）、組版の計測結果→`LayoutReport` |
| 読み取りモデル | 表示用に集約を読み込まず取得する軽量なデータ | `WorkSummary`（作品一覧） |
| Composition Root | 実装クラスを組み立てて注入する場所 | `presentation/bootstrap/container.py` |
| チェックポイント | 生成ジョブの途中成果物の保存 | 再試行（P1）で工程をやり直さずに再利用する |

```
presentation → application → domain ← infrastructure
                    ↑                       │
                    └──── ports / dto ──────┘
```

---

## 9. 略語・頭字語・ID体系

| 略語 | 正式名称 | 意味・使用箇所 |
| --- | --- | --- |
| PRD | Product Requirements Document | `docs/product-requirements.md` |
| DDD | Domain-Driven Design | 設計手法（`.claude/guides/ddd.md`） |
| TDD | Test-Driven Development | 実装手法（`.claude/guides/tdd.md`） |
| LT | Lightning Talk | 主な利用シーン（作品の発表・デモ） |
| MVP | Minimum Viable Product | P0機能だけで動くプロトタイプ |
| E2E | End-to-End | 画面操作を通したテスト |
| VO | Value Object | 値オブジェクト |
| FR-xxx | Functional Requirement | 機能要求のID（PRD第5章） |
| NFR-xx | Non-Functional Requirement | 非機能要求のID（PRD第9章） |
| QA-xx | Quality Assurance item | 品質評価項目のID（PRD第10章） |
| AC-xx | Acceptance Criteria | 受け入れシナリオのID（PRD第11章） |
| UI-xx | User Interface | 画面のID（PRD第7章） |
| UC-xx | Use Case | ユースケースのID（機能設計書第6章） |
| TBD-xx | To Be Determined | 未決定事項のID（PRD第15章） |
| F-xx | Feature | PRDの機能のまとまり（F-01〜F-11） |
| P0 / P1 / P2 | Priority | 優先度（必須 / 重要 / できれば） |
