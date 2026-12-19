-- 初期スキーマ（docs/architecture.md 6.2節）
-- ID は UUID 文字列、日時は UTC の ISO 8601 文字列、列挙型は値（value）で保存する。

-- 作品集約 ------------------------------------------------------------------

CREATE TABLE works (
    id TEXT PRIMARY KEY,
    event_query TEXT NOT NULL,
    medium TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX idx_works_created_at ON works (created_at);
CREATE INDEX idx_works_medium ON works (medium);

-- バージョンは挿入のみで更新しない（FR-304）
CREATE TABLE versions (
    id TEXT PRIMARY KEY,
    work_id TEXT NOT NULL REFERENCES works (id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    parent_number INTEGER,
    origin_kind TEXT NOT NULL,
    changed_elements TEXT NOT NULL,  -- JSON配列
    instruction TEXT,
    title TEXT NOT NULL,
    headline TEXT,
    body TEXT NOT NULL,
    publisher TEXT NOT NULL,
    issue_date_text TEXT NOT NULL,
    issue_year INTEGER NOT NULL,
    issue_month INTEGER,
    issue_day INTEGER,
    issue_precision TEXT NOT NULL,
    settings TEXT NOT NULL,  -- JSON
    saved_at TEXT NOT NULL,
    UNIQUE (work_id, number)
);

-- 歴史調査のスナップショット（バージョンごと）
CREATE TABLE research_snapshots (
    version_id TEXT PRIMARY KEY REFERENCES versions (id) ON DELETE CASCADE,
    official_name TEXT NOT NULL,
    location TEXT NOT NULL,
    summary TEXT NOT NULL,
    background TEXT NOT NULL,
    reporting_year INTEGER NOT NULL,
    reporting_month INTEGER,
    reporting_day INTEGER,
    reporting_precision TEXT NOT NULL,
    reporting_place TEXT NOT NULL,
    selection_reason TEXT NOT NULL,
    uncertainties TEXT NOT NULL,  -- JSON配列
    later_developments TEXT NOT NULL,  -- JSON配列
    wareki_hint TEXT  -- JSON（なければ NULL）
);

CREATE TABLE sources (
    id INTEGER PRIMARY KEY,
    version_id TEXT NOT NULL REFERENCES versions (id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    source_id TEXT NOT NULL,
    title TEXT NOT NULL,
    origin TEXT NOT NULL,
    url TEXT,
    retrieved_at TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    UNIQUE (version_id, source_id)
);
CREATE INDEX idx_sources_version_id ON sources (version_id);

CREATE TABLE claims (
    id INTEGER PRIMARY KEY,
    version_id TEXT NOT NULL REFERENCES versions (id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    text TEXT NOT NULL,
    kind TEXT NOT NULL,
    target TEXT NOT NULL,
    source_ids TEXT NOT NULL,  -- JSON配列
    note TEXT NOT NULL
);
CREATE INDEX idx_claims_version_id ON claims (version_id);

-- 考証結果（考証していないバージョンは行なし）
CREATE TABLE reviews (
    version_id TEXT PRIMARY KEY REFERENCES versions (id) ON DELETE CASCADE,
    mandatory TEXT NOT NULL,  -- JSON
    scores TEXT NOT NULL,  -- JSON
    findings TEXT NOT NULL,  -- JSON配列
    reviewed_at TEXT NOT NULL
);

-- 画像素材（複数のバージョンで共有しうるため、作品の削除では消さない）
-- ファイルの場所は id から決まる（LocalAssetStore）
CREATE TABLE image_assets (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    origin TEXT NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    prompt TEXT
);

CREATE TABLE version_assets (
    version_id TEXT NOT NULL REFERENCES versions (id) ON DELETE CASCADE,
    role TEXT NOT NULL,  -- background / illustration / composite / thumbnail
    asset_id TEXT NOT NULL REFERENCES image_assets (id),
    PRIMARY KEY (version_id, role)
);
CREATE INDEX idx_version_assets_asset_id ON version_assets (asset_id);

-- 生成ジョブ集約 ----------------------------------------------------------------
-- 作品・バージョンは ID でだけ参照し、外部キーを張らない（集約をまたぐ参照）

CREATE TABLE generation_jobs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    work_id TEXT,
    base_version_id TEXT,
    target_elements TEXT NOT NULL,  -- JSON配列
    current_step TEXT,
    completed_steps TEXT NOT NULL,  -- JSON配列
    revision_count INTEGER NOT NULL,
    failure TEXT,  -- JSON（失敗したジョブのみ）
    settings TEXT NOT NULL,  -- JSON
    result_version_id TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT
);
CREATE INDEX idx_generation_jobs_status ON generation_jobs (status);

CREATE TABLE usage_records (
    id INTEGER PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES generation_jobs (id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    step TEXT NOT NULL,
    model_name TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    image_count INTEGER NOT NULL,
    estimated_cost_usd REAL
);
CREATE INDEX idx_usage_records_job_id ON usage_records (job_id);
