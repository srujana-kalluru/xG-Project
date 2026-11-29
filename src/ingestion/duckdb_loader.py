"""
Load staged (canonical) shot data into the DuckDB analytical database.

Schema:
  shots        — canonical shot fact table
  quality_log  — per-load quality issues
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

DB_PATH = Path("data/db/analytics.duckdb")

CREATE_SHOTS = """
CREATE TABLE IF NOT EXISTS shots (
    -- Identity
    source_name             VARCHAR NOT NULL,
    source_model            VARCHAR,
    source_match_id         VARCHAR NOT NULL,
    source_event_id         VARCHAR,
    source_shot_id          VARCHAR,
    canonical_match_id      VARCHAR NOT NULL,

    -- Match context
    match_date              DATE,
    season                  VARCHAR NOT NULL,
    competition             VARCHAR NOT NULL,
    home_team               VARCHAR,
    away_team               VARCHAR,
    venue                   VARCHAR,
    home_away               VARCHAR,
    opponent                VARCHAR,

    -- Team / player
    shooting_team_id        VARCHAR,
    shooting_team_name      VARCHAR,
    shooter_id              VARCHAR,
    shooter_name            VARCHAR,
    assister_id             VARCHAR,
    assister_name           VARCHAR,
    player_position         VARCHAR,

    -- Time
    period                  INTEGER,
    minute                  INTEGER,
    second                  INTEGER,
    elapsed_seconds         DOUBLE,
    stoppage_time_flag      BOOLEAN,
    extra_time_flag         BOOLEAN,

    -- Score / game state
    home_score_before       INTEGER,
    away_score_before       INTEGER,
    manutd_score_before     INTEGER,
    opponent_score_before   INTEGER,
    manutd_goal_difference_before INTEGER,
    game_state              VARCHAR,

    -- Shot / xG
    xg                      DOUBLE,
    provider_outcome        VARCHAR,
    canonical_outcome       VARCHAR,
    is_goal                 BOOLEAN NOT NULL,
    is_penalty              BOOLEAN NOT NULL,
    is_shootout             BOOLEAN NOT NULL,
    is_own_goal             BOOLEAN NOT NULL,
    is_disallowed           BOOLEAN,

    -- Spatial
    raw_x                   DOUBLE,
    raw_y                   DOUBLE,
    attacking_x             DOUBLE,
    attacking_y             DOUBLE,
    coordinate_system       VARCHAR,
    distance                DOUBLE,
    angle                   DOUBLE,
    derived_zone            VARCHAR,

    -- Shot detail
    body_part               VARCHAR,
    situation               VARCHAR,
    assist_type             VARCHAR,
    assist_event_type       VARCHAR,
    first_time              BOOLEAN,
    is_header               BOOLEAN,
    is_set_piece            BOOLEAN,
    is_fast_break           BOOLEAN,
    is_volley               BOOLEAN,
    is_one_on_one           BOOLEAN,
    is_big_chance           BOOLEAN,
    is_assisted             BOOLEAN,
    is_individual_play      BOOLEAN,
    is_on_target            BOOLEAN,
    is_blocked              BOOLEAN,
    play_pattern            VARCHAR,
    shot_zone               VARCHAR,
    shot_target             VARCHAR,
    goal_mouth_y            DOUBLE,
    goal_mouth_z            DOUBLE,
    blocked_x               DOUBLE,
    blocked_y               DOUBLE,
    xg_model                VARCHAR,

    -- Quality / provenance
    record_validity         VARCHAR NOT NULL,
    exclusion_reason        VARCHAR,
    source_file             VARCHAR,
    extraction_version      VARCHAR,
    transformation_version  VARCHAR
)
"""

CREATE_QUALITY_LOG = """
CREATE TABLE IF NOT EXISTS quality_log (
    loaded_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    source_name     VARCHAR,
    competition     VARCHAR,
    season          VARCHAR,
    check_name      VARCHAR,
    level           VARCHAR,
    message         VARCHAR,
    affected_rows   INTEGER
)
"""


def get_connection(db_path: Path = DB_PATH) -> duckdb.DuckDBPyConnection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(CREATE_SHOTS)
    con.execute(CREATE_QUALITY_LOG)
    return con


STAGED_DIR = Path("data/staged")


def upsert_shots(
    df: pd.DataFrame,
    competition: str,
    season: str,
    db_path: Path = DB_PATH,
) -> int:
    """
    Write staged data as Parquet then load into DuckDB.
    Returns the number of rows inserted.
    """
    if df.empty:
        return 0
    df = _coerce_dtypes(df)
    source = str(df["source_name"].iloc[0])

    # Write staged parquet (durable artefact; DuckDB reads from it)
    staged_path = STAGED_DIR / source / competition
    staged_path.mkdir(parents=True, exist_ok=True)
    parquet_file = staged_path / f"{season.replace('/', '_')}.parquet"
    df.to_parquet(parquet_file, index=False)

    con = get_connection(db_path)
    con.execute(
        "DELETE FROM shots WHERE source_name = ? AND competition = ? AND season = ?",
        [source, competition, season],
    )
    con.execute(f"INSERT INTO shots SELECT * FROM read_parquet('{parquet_file}')")
    n = con.execute(
        "SELECT COUNT(*) FROM shots WHERE source_name = ? AND competition = ? AND season = ?",
        [source, competition, season],
    ).fetchone()[0]
    con.commit()
    con.close()
    return n


def _coerce_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure object columns holding pd.NA are cast to proper nullable types."""
    df = df.copy()
    int_cols = [
        "home_score_before", "away_score_before", "manutd_score_before",
        "opponent_score_before", "manutd_goal_difference_before",
        "period", "minute", "second",
    ]
    for col in int_cols:
        if col in df.columns:
            df[col] = pd.array(df[col], dtype="Int64")
    bool_cols = [
        "stoppage_time_flag", "extra_time_flag", "first_time",
        "is_header", "is_set_piece", "is_fast_break", "is_volley",
        "is_one_on_one", "is_big_chance", "is_assisted", "is_individual_play",
        "is_on_target", "is_blocked", "is_disallowed",
    ]
    for col in bool_cols:
        if col in df.columns:
            df[col] = pd.array(df[col], dtype="boolean")
    return df


def log_quality_issues(
    issues: list,
    source_name: str,
    competition: str,
    season: str,
    db_path: Path = DB_PATH,
) -> None:
    if not issues:
        return
    con = get_connection(db_path)
    rows = [
        (source_name, competition, season, i.check, i.level, i.message, int(i.affected_rows))
        for i in issues
    ]
    con.executemany(
        "INSERT INTO quality_log (source_name, competition, season, check_name, level, message, affected_rows) VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    con.close()


def query(sql: str, db_path: Path = DB_PATH) -> pd.DataFrame:
    con = get_connection(db_path)
    result = con.execute(sql).df()
    con.close()
    return result
