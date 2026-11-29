"""
Phase 3: dimension table builders.

Derives dim_match and dim_player directly from the raw shots.parquet
(no separate matches file exists in OpenPlay v0.1.0).

dim_manager is populated from the MANAGER_SPELLS constant — a curated
list of Man United managers with their tenure start/end by season.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.staging.openplay import COMP_MAP, SEASON_TO_CANONICAL

# Man Utd managers since 2014/15 with season boundaries.
# start_season / end_season are canonical labels (e.g. "2017/18").
# "present" end_season means the spell continues past the data window.
MANAGER_SPELLS = [
    {"manager_name": "Louis van Gaal",   "start_season": "2014/15", "end_season": "2015/16"},
    {"manager_name": "José Mourinho",    "start_season": "2016/17", "end_season": "2018/19"},
    {"manager_name": "Ole Gunnar Solskjær", "start_season": "2018/19", "end_season": "2021/22"},
    {"manager_name": "Ralf Rangnick",    "start_season": "2021/22", "end_season": "2021/22"},
    {"manager_name": "Erik ten Hag",     "start_season": "2022/23", "end_season": "2024/25"},
    {"manager_name": "Rúben Amorim",     "start_season": "2024/25", "end_season": "present"},
]

# Seasons that had mid-season manager changes — both names apply
SPLIT_SEASONS: dict[str, list[str]] = {
    "2018/19": ["José Mourinho", "Ole Gunnar Solskjær"],
    "2021/22": ["Ole Gunnar Solskjær", "Ralf Rangnick"],
    "2024/25": ["Erik ten Hag", "Rúben Amorim"],
}

MANUTD_TEAM_ID = "32"
IN_SCOPE_COMPS = {"eng", "ucl", "uel"}
IN_SCOPE_SEASONS = set(SEASON_TO_CANONICAL.keys())


def build_dim_match(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Derive dim_match from raw shots.parquet for all Man Utd in-scope matches.

    Columns returned:
        canonical_match_id, source_match_id, competition, season,
        home_team_id, home_team, away_team_id, away_team
    """
    mu_matches = raw[
        (raw["team"] == "Man Utd")
        & (raw["comp"].isin(IN_SCOPE_COMPS))
        & (raw["season"].isin(IN_SCOPE_SEASONS))
    ]["match_id"].unique()

    scope = raw[raw["match_id"].isin(mu_matches)].copy()

    rows = []
    for match_id, grp in scope.groupby("match_id"):
        comp = grp["comp"].iloc[0]
        season_code = grp["season"].iloc[0]

        home_rows = grp[grp["is_home"] == True]
        away_rows = grp[grp["is_home"] == False]

        if not home_rows.empty:
            home_team_id = str(int(home_rows["team_id"].iloc[0]))
            home_team = home_rows["team"].iloc[0]
        else:
            # derive from opponent_id of an away-side row
            opp_row = away_rows.iloc[0]
            home_team_id = str(int(opp_row["opponent_id"]))
            home_team = None  # name not available without join

        if not away_rows.empty:
            away_team_id = str(int(away_rows["team_id"].iloc[0]))
            away_team = away_rows["team"].iloc[0]
        else:
            opp_row = home_rows.iloc[0]
            away_team_id = str(int(opp_row["opponent_id"]))
            away_team = None

        canonical_season = SEASON_TO_CANONICAL.get(season_code, season_code)
        canonical_comp = COMP_MAP.get(comp, comp)
        canonical_match_id = f"{comp}_{season_code}_{match_id}"

        rows.append({
            "canonical_match_id": canonical_match_id,
            "source_match_id": str(match_id),
            "competition": canonical_comp,
            "season": canonical_season,
            "home_team_id": home_team_id,
            "home_team": home_team,
            "away_team_id": away_team_id,
            "away_team": away_team,
        })

    return pd.DataFrame(rows)


def build_dim_player(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Derive dim_player from raw shots.parquet — all players who appear
    in Man Utd in-scope matches.
    """
    scope = raw[
        (raw["comp"].isin(IN_SCOPE_COMPS))
        & (raw["season"].isin(IN_SCOPE_SEASONS))
    ]
    players = (
        scope[["player_id", "player"]]
        .dropna(subset=["player_id"])
        .drop_duplicates("player_id")
        .rename(columns={"player_id": "player_id", "player": "player_name"})
        .assign(player_id=lambda df: df["player_id"].astype(str))
        .sort_values("player_id")
        .reset_index(drop=True)
    )
    return players


def build_dim_manager() -> pd.DataFrame:
    """
    Return the Man Utd manager dimension from MANAGER_SPELLS.
    Includes a 'seasons' list for easy join by season label.
    """
    all_seasons = sorted(SEASON_TO_CANONICAL.values())
    rows = []
    for spell in MANAGER_SPELLS:
        start = spell["start_season"]
        end = spell["end_season"]
        applicable = [
            s for s in all_seasons
            if s >= start and (end == "present" or s <= end)
        ]
        for season in applicable:
            managers = SPLIT_SEASONS.get(season, [spell["manager_name"]])
            for mgr in managers:
                if mgr == spell["manager_name"]:
                    rows.append({
                        "season": season,
                        "manager_name": spell["manager_name"],
                        "is_split_season": season in SPLIT_SEASONS,
                    })
    # deduplicate (split seasons insert duplicates)
    df = pd.DataFrame(rows).drop_duplicates(["season", "manager_name"]).sort_values(["season", "manager_name"]).reset_index(drop=True)
    return df
