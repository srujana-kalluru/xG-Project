"""
Phase 3 canonical model builder.

Builds dimension tables, reconstructs game states, enriches shots, and
writes everything back to DuckDB and curated Parquet.

Usage:
    python -m src.canonical.build [--raw-dir data/raw/openplay]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import pandas as pd

from src.canonical.dimensions import build_dim_match, build_dim_manager, build_dim_player
from src.ingestion.duckdb_loader import DB_PATH, get_connection
from src.transformations.enrich import enrich_shots

RAW_SHOTS = Path("data/raw/openplay/shots.parquet")
CURATED_DIR = Path("data/curated/dimensions")

CREATE_DIM_MATCH = """
CREATE OR REPLACE TABLE dim_match (
    canonical_match_id  VARCHAR PRIMARY KEY,
    source_match_id     VARCHAR NOT NULL,
    competition         VARCHAR NOT NULL,
    season              VARCHAR NOT NULL,
    home_team_id        VARCHAR,
    home_team           VARCHAR,
    away_team_id        VARCHAR,
    away_team           VARCHAR
)
"""

CREATE_DIM_PLAYER = """
CREATE OR REPLACE TABLE dim_player (
    player_id    VARCHAR PRIMARY KEY,
    player_name  VARCHAR
)
"""

CREATE_DIM_MANAGER = """
CREATE OR REPLACE TABLE dim_manager (
    season            VARCHAR NOT NULL,
    manager_name      VARCHAR NOT NULL,
    is_split_season   BOOLEAN,
    PRIMARY KEY (season, manager_name)
)
"""

GAME_STATE_COLS = [
    "home_score_before", "away_score_before",
    "manutd_score_before", "opponent_score_before",
    "manutd_goal_difference_before", "game_state",
]

MATCH_CONTEXT_COLS = ["home_team", "away_team"]
MANAGER_COLS = ["manager_name", "is_split_season_manager"]


def build(raw_shots_path: Path = RAW_SHOTS, db_path: Path = DB_PATH) -> None:
    print(f"Loading raw shots from {raw_shots_path} ...")
    raw = pd.read_parquet(raw_shots_path)

    # --- Dimension tables ---
    print("Building dim_match ...")
    dim_match = build_dim_match(raw)
    print(f"  {len(dim_match):,} matches")

    print("Building dim_player ...")
    dim_player = build_dim_player(raw)
    print(f"  {len(dim_player):,} players")

    print("Building dim_manager ...")
    dim_manager = build_dim_manager()
    print(f"  {len(dim_manager):,} manager-season rows")

    # Save curated Parquet (not committed to git)
    CURATED_DIR.mkdir(parents=True, exist_ok=True)
    dim_match.to_parquet(CURATED_DIR / "dim_match.parquet", index=False)
    dim_player.to_parquet(CURATED_DIR / "dim_player.parquet", index=False)
    dim_manager.to_parquet(CURATED_DIR / "dim_manager.parquet", index=False)
    print(f"Dimension Parquet files saved to {CURATED_DIR}/")

    # --- Load dimensions to DuckDB ---
    con = get_connection(db_path)
    _load_dim(con, "dim_match", CREATE_DIM_MATCH, CURATED_DIR / "dim_match.parquet")
    _load_dim(con, "dim_player", CREATE_DIM_PLAYER, CURATED_DIR / "dim_player.parquet")
    _load_dim(con, "dim_manager", CREATE_DIM_MANAGER, CURATED_DIR / "dim_manager.parquet")
    con.commit()
    con.close()
    print("Dimension tables loaded to DuckDB.")

    # --- Enrich shots ---
    print("Loading canonical shots from DuckDB ...")
    con = get_connection(db_path)
    shots = con.execute("SELECT * FROM shots").df()
    con.close()
    print(f"  {len(shots):,} shots loaded")

    print("Enriching shots with game state and match context ...")
    enriched = enrich_shots(shots, dim_match, dim_manager, all_raw_shots=raw)
    print(f"  {len(enriched):,} shots enriched")

    # Validate game state coverage
    null_gs = enriched["game_state"].isna().sum()
    null_home = enriched["home_team"].isna().sum()
    print(f"  NULL game_state: {null_gs:,} ({100*null_gs/len(enriched):.1f}%)")
    print(f"  NULL home_team:  {null_home:,} ({100*null_home/len(enriched):.1f}%)")

    game_state_dist = enriched["game_state"].value_counts().to_dict()
    print(f"  Game state distribution: {game_state_dist}")

    # --- Write enriched shots back to DuckDB ---
    print("Writing enriched shots back to DuckDB ...")
    _update_shots_enrichment(enriched, db_path)
    print("Done.")


def _load_dim(con: duckdb.DuckDBPyConnection, table: str, ddl: str, parquet: Path) -> None:
    con.execute(ddl)
    con.execute(f"INSERT INTO {table} SELECT * FROM read_parquet('{parquet}')")
    n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"  {table}: {n:,} rows")


def _update_shots_enrichment(enriched: pd.DataFrame, db_path: Path) -> None:
    """
    Update score/game_state/match_context/manager columns on the shots table
    via a staged Parquet + DELETE+INSERT cycle.
    """
    staged_path = Path("data/staged/openplay/_enriched_all.parquet")
    staged_path.parent.mkdir(parents=True, exist_ok=True)

    # Build a slim update Parquet — key + enrichment columns only
    update_cols = GAME_STATE_COLS + MATCH_CONTEXT_COLS + ["manager_name", "is_split_season_manager"]
    keep = ["source_shot_id"] + [c for c in update_cols if c in enriched.columns]
    to_write = enriched[keep].drop_duplicates("source_shot_id")
    to_write.to_parquet(staged_path, index=False)

    con = get_connection(db_path)

    # Add new columns if they don't exist
    _add_col_if_missing(con, "shots", "home_team", "VARCHAR")
    _add_col_if_missing(con, "shots", "away_team", "VARCHAR")
    _add_col_if_missing(con, "shots", "home_team_id", "VARCHAR")
    _add_col_if_missing(con, "shots", "away_team_id", "VARCHAR")
    _add_col_if_missing(con, "shots", "manager_name", "VARCHAR")
    _add_col_if_missing(con, "shots", "is_split_season_manager", "BOOLEAN")

    staged_path_str = str(staged_path)
    _bulk_update_from_parquet(con, staged_path_str, [c for c in update_cols if c in enriched.columns])

    n = con.execute(
        "SELECT COUNT(*) FROM shots WHERE game_state IS NOT NULL"
    ).fetchone()[0]
    print(f"  {n:,} shots now have game_state populated")

    con.commit()
    con.close()


def _bulk_update_from_parquet(
    con: duckdb.DuckDBPyConnection, parquet_path: str, update_cols: list[str]
) -> None:
    """Update shots table in-place from a staged Parquet using a temp table join."""
    con.execute(
        f"CREATE OR REPLACE TEMP TABLE _enrich_staging AS "
        f"SELECT source_shot_id, {', '.join(update_cols)} "
        f"FROM read_parquet('{parquet_path}')"
    )
    set_clause = ", ".join(
        f"{c} = _enrich_staging.{c}" for c in update_cols
    )
    con.execute(
        f"UPDATE shots SET {set_clause} "
        f"FROM _enrich_staging "
        f"WHERE shots.source_shot_id = _enrich_staging.source_shot_id"
    )
    con.execute("DROP TABLE IF EXISTS _enrich_staging")


def _add_col_if_missing(con: duckdb.DuckDBPyConnection, table: str, col: str, dtype: str) -> None:
    existing = {
        r[0] for r in con.execute(
            f"SELECT column_name FROM information_schema.columns WHERE table_name='{table}'"
        ).fetchall()
    }
    if col not in existing:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {dtype}")


# Full list of shots schema columns (must match DDL in duckdb_loader.py)
_SHOTS_SCHEMA_COLS = [
    "source_name", "source_model", "source_match_id", "source_event_id", "source_shot_id",
    "canonical_match_id", "match_date", "season", "competition", "home_team", "away_team",
    "venue", "home_away", "opponent", "shooting_team_id", "shooting_team_name",
    "shooter_id", "shooter_name", "assister_id", "assister_name", "player_position",
    "period", "minute", "second", "elapsed_seconds", "stoppage_time_flag", "extra_time_flag",
    "home_score_before", "away_score_before", "manutd_score_before", "opponent_score_before",
    "manutd_goal_difference_before", "game_state", "xg", "provider_outcome", "canonical_outcome",
    "is_goal", "is_penalty", "is_shootout", "is_own_goal", "is_disallowed",
    "raw_x", "raw_y", "attacking_x", "attacking_y", "coordinate_system", "distance", "angle",
    "derived_zone", "body_part", "situation", "assist_type", "assist_event_type", "first_time",
    "is_header", "is_set_piece", "is_fast_break", "is_volley", "is_one_on_one", "is_big_chance",
    "is_assisted", "is_individual_play", "is_on_target", "is_blocked", "play_pattern",
    "shot_zone", "shot_target", "goal_mouth_y", "goal_mouth_z", "blocked_x", "blocked_y",
    "xg_model", "record_validity", "exclusion_reason", "source_file", "extraction_version",
    "transformation_version",
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", type=Path, default=RAW_SHOTS.parent)
    args = parser.parse_args()
    build(raw_shots_path=args.raw_dir / "shots.parquet")
