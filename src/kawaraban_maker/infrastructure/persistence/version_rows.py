"""バージョン ⇔ versions と関連テーブルの行の変換（SqliteWorkRepository から使う）."""

import sqlite3
from collections import defaultdict
from uuid import UUID

from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.shared.review_result import ReviewResult
from kawaraban_maker.domain.models.work.article import Article
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.historical_date import DatePrecision, HistoricalDate
from kawaraban_maker.domain.models.work.historical_research import (
    HistoricalResearch,
    ReportingPoint,
)
from kawaraban_maker.domain.models.work.image_asset import (
    AssetKind,
    AssetOrigin,
    ImageAsset,
    ImageAssetSet,
)
from kawaraban_maker.domain.models.work.issue_date import IssueDate
from kawaraban_maker.domain.models.work.source import Source
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind
from kawaraban_maker.infrastructure.persistence import codecs

_INSERT_VERSION = """
INSERT INTO versions (
    id, work_id, number, parent_number, origin_kind, changed_elements, instruction,
    title, headline, body, publisher, issue_date_text, issue_year, issue_month, issue_day,
    issue_precision, settings, saved_at
) VALUES (
    :id, :work_id, :number, :parent_number, :origin_kind, :changed_elements, :instruction,
    :title, :headline, :body, :publisher, :issue_date_text, :issue_year, :issue_month,
    :issue_day, :issue_precision, :settings, :saved_at
)
"""
_INSERT_RESEARCH = """
INSERT INTO research_snapshots (
    version_id, official_name, location, summary, background, reporting_year,
    reporting_month, reporting_day, reporting_precision, reporting_place, selection_reason,
    uncertainties, later_developments, wareki_hint
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""
_INSERT_SOURCE = """
INSERT INTO sources (version_id, position, source_id, title, origin, url, retrieved_at, excerpt)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""
_INSERT_CLAIM = """
INSERT INTO claims (version_id, position, text, kind, target, source_ids, note)
VALUES (?, ?, ?, ?, ?, ?, ?)
"""
_INSERT_REVIEW = """
INSERT INTO reviews (version_id, mandatory, scores, findings, reviewed_at) VALUES (?, ?, ?, ?, ?)
"""
_INSERT_ASSET = """
INSERT OR IGNORE INTO image_assets (id, kind, origin, width, height, sha256, prompt)
VALUES (?, ?, ?, ?, ?, ?, ?)
"""
_INSERT_VERSION_ASSET = "INSERT INTO version_assets (version_id, role, asset_id) VALUES (?, ?, ?)"
_OF_WORK = "version_id IN (SELECT id FROM versions WHERE work_id = ?)"


# 書き込み ---------------------------------------------------------------------


def insert_version(conn: sqlite3.Connection, work_id: UUID, version: Version) -> None:
    """バージョンと関連行を挿入する（更新はしない: FR-304）."""
    version_id = str(version.version_id)
    conn.execute(_INSERT_VERSION, _version_params(work_id, version))
    _insert_research(conn, version_id, version.research)
    if version.review is not None:
        conn.execute(_INSERT_REVIEW, (version_id, *codecs.encode_review(version.review)))
    for kind in AssetKind:
        asset = version.assets.get(kind)
        if asset is not None:
            conn.execute(_INSERT_ASSET, _asset_params(asset))
            conn.execute(_INSERT_VERSION_ASSET, (version_id, kind.value, str(asset.asset_id)))


def _version_params(work_id: UUID, version: Version) -> dict[str, object]:
    article, origin, issue = version.article, version.origin, version.issue_date
    return {
        "id": str(version.version_id),
        "work_id": str(work_id),
        "number": version.number,
        "parent_number": version.parent_number,
        "origin_kind": origin.kind.value,
        "changed_elements": codecs.encode_elements(origin.changed_elements),
        "instruction": origin.instruction,
        "title": article.title,
        "headline": article.headline,
        "body": article.body,
        "publisher": version.publisher.name,
        "issue_date_text": issue.display_text,
        "issue_year": issue.date.year,
        "issue_month": issue.date.month,
        "issue_day": issue.date.day,
        "issue_precision": issue.date.precision.value,
        "settings": codecs.encode_settings(version.settings),
        "saved_at": codecs.encode_datetime(version.saved_at),
    }


def _insert_research(
    conn: sqlite3.Connection, version_id: str, research: HistoricalResearch
) -> None:
    point = research.reporting_point
    conn.execute(
        _INSERT_RESEARCH,
        (
            version_id,
            research.official_name,
            research.location,
            research.summary,
            research.background,
            point.date.year,
            point.date.month,
            point.date.day,
            point.date.precision.value,
            point.place,
            point.selection_reason,
            codecs.encode_strings(research.uncertainties),
            codecs.encode_later_developments(research.later_developments),
            codecs.encode_wareki(research.wareki_hint),
        ),
    )
    conn.executemany(
        _INSERT_SOURCE,
        [
            (
                version_id,
                position,
                str(s.source_id),
                s.title,
                s.origin,
                s.url,
                codecs.encode_datetime(s.retrieved_at),
                s.excerpt,
            )
            for position, s in enumerate(research.sources)
        ],
    )
    conn.executemany(
        _INSERT_CLAIM,
        [
            (
                version_id,
                position,
                c.text,
                c.kind.value,
                c.target.value,
                codecs.encode_uuids(c.source_ids),
                c.note,
            )
            for position, c in enumerate(research.claims)
        ],
    )


def _asset_params(asset: ImageAsset) -> tuple[object, ...]:
    return (
        str(asset.asset_id),
        asset.kind.value,
        asset.origin.value,
        asset.width,
        asset.height,
        asset.sha256,
        asset.prompt,
    )


# 読み出し ---------------------------------------------------------------------


def _group(rows: list[sqlite3.Row]) -> dict[str, list[sqlite3.Row]]:
    grouped: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for row in rows:
        grouped[row["version_id"]].append(row)
    return grouped


def load_versions(conn: sqlite3.Connection, work_id: UUID) -> list[Version]:
    """作品の全バージョンを番号順に組み立てる（関連テーブルは作品単位でまとめて読む）."""
    key = (str(work_id),)
    rows = conn.execute("SELECT * FROM versions WHERE work_id = ? ORDER BY number", key).fetchall()
    research = {r["version_id"]: r for r in _select(conn, "research_snapshots", key)}
    reviews = {r["version_id"]: r for r in _select(conn, "reviews", key)}
    sources = _group(_select(conn, "sources", key, "position"))
    claims = _group(_select(conn, "claims", key, "position"))
    assets = _group(
        conn.execute(
            "SELECT va.version_id, va.role, a.* FROM version_assets va "
            f"JOIN image_assets a ON a.id = va.asset_id WHERE va.{_OF_WORK}",
            key,
        ).fetchall()
    )
    versions = []
    for row in rows:
        version_id = row["id"]
        settings = codecs.decode_settings(row["settings"])
        draft = VersionDraft(
            article=Article(settings.medium, row["title"], row["body"], row["headline"]),
            publisher=Publisher(row["publisher"]),
            issue_date=IssueDate(
                _to_date(row, "issue_year", "issue_month", "issue_day", "issue_precision"),
                row["issue_date_text"],
            ),
            research=_to_research(research[version_id], sources[version_id], claims[version_id]),
            assets=_to_assets(assets[version_id]),
            review=_to_review(reviews.get(version_id)),
            settings=settings,
            origin=VersionOrigin(
                VersionOriginKind(row["origin_kind"]),
                codecs.decode_elements(row["changed_elements"]),
                row["instruction"],
            ),
        )
        saved_at = codecs.decode_datetime(row["saved_at"])
        versions.append(
            Version(UUID(version_id), row["number"], row["parent_number"], draft, saved_at)
        )
    return versions


def _select(
    conn: sqlite3.Connection, table: str, key: tuple[str], order: str = "version_id"
) -> list[sqlite3.Row]:
    # table・order は本モジュール内の固定値だけを渡す
    return conn.execute(
        f"SELECT * FROM {table} WHERE {_OF_WORK} ORDER BY version_id, {order}", key
    ).fetchall()


def _to_date(row: sqlite3.Row, year: str, month: str, day: str, precision: str) -> HistoricalDate:
    return HistoricalDate(row[year], DatePrecision(row[precision]), row[month], row[day])


def _to_research(
    row: sqlite3.Row, source_rows: list[sqlite3.Row], claim_rows: list[sqlite3.Row]
) -> HistoricalResearch:
    reporting = _to_date(
        row, "reporting_year", "reporting_month", "reporting_day", "reporting_precision"
    )
    return HistoricalResearch(
        official_name=row["official_name"],
        reporting_point=ReportingPoint(reporting, row["reporting_place"], row["selection_reason"]),
        location=row["location"],
        summary=row["summary"],
        background=row["background"],
        uncertainties=codecs.decode_strings(row["uncertainties"]),
        sources=tuple(
            Source(
                source_id=UUID(s["source_id"]),
                title=s["title"],
                origin=s["origin"],
                url=s["url"],
                retrieved_at=codecs.decode_datetime(s["retrieved_at"]),
                excerpt=s["excerpt"],
            )
            for s in source_rows
        ),
        claims=tuple(
            Claim(
                text=c["text"],
                kind=ClaimKind(c["kind"]),
                target=ElementKind(c["target"]),
                source_ids=codecs.decode_uuids(c["source_ids"]),
                note=c["note"],
            )
            for c in claim_rows
        ),
        later_developments=codecs.decode_later_developments(row["later_developments"]),
        wareki_hint=codecs.decode_wareki(row["wareki_hint"]),
    )


def _to_review(row: sqlite3.Row | None) -> ReviewResult | None:
    if row is None:
        return None
    return codecs.decode_review(
        row["mandatory"], row["scores"], row["findings"], row["reviewed_at"]
    )


def _to_assets(rows: list[sqlite3.Row]) -> ImageAssetSet:
    by_role = {
        AssetKind(row["role"]): ImageAsset(
            asset_id=UUID(row["id"]),
            kind=AssetKind(row["kind"]),
            origin=AssetOrigin(row["origin"]),
            width=row["width"],
            height=row["height"],
            sha256=row["sha256"],
            prompt=row["prompt"],
        )
        for row in rows
    }
    return ImageAssetSet(
        background=by_role[AssetKind.BACKGROUND],
        composite=by_role[AssetKind.COMPOSITE],
        thumbnail=by_role[AssetKind.THUMBNAIL],
        illustration=by_role.get(AssetKind.ILLUSTRATION),
    )
