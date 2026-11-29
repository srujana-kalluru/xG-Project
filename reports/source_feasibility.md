# Source Feasibility Report — Phase 0

**Generated:** 2026-11-29  
**Updated:** 2026-11-29 (post live-inspection)  
**Status:** UPDATED — live inspection of OpenPlay completed; Understat smoke test pending  
**Decision required:** Confirm primary source before Phase 1

---

## 1. Candidate sources

### 1.1 OpenPlay ✅ RECOMMENDED PRIMARY

| Attribute | Value | Confidence |
|-----------|-------|-----------|
| Repository | https://github.com/nlbair/openplay | Verified |
| Data type | Event-level, shot-level, xG (all shots) | Verified |
| Licence | Attribution only — any purpose including commercial | Verified (LICENSE file) |
| Attribution required | "openplay (Noah Bair)" + repo link | Verified |
| xG model | Noah Bair's own model (not a licensed provider) | Verified |
| Event data source | Collected from public match pages (unnamed) | Verified — exact source not disclosed |
| Access method | `openplay-py` Python package; Parquet + DuckDB direct | Verified |
| Package status | v0.1.0 preview; 5 commits, 0 stars, 0 forks | Verified — early stage |
| PL coverage | 2014/15 – 2025/26 ✅ | Verified — covers all 9 required seasons |
| UCL / UEL | 2014/15 – 2025/26 (main phases only, no qualifiers) | Verified |
| FA Cup / EFL Cup | Not confirmed — verify via coverage.csv | TBD |
| Total matches | 26,575 (26,536 with events, 99.85%) | Verified |
| Shot table | 669,404 rows, 52 columns | Verified (DATA_DICTIONARY.md) |
| Coordinate system | 0–100 on both axes; attacking direction = x → 100 | Verified |
| Known-gaps register | `known_gaps.csv` (1,606 rows) + `data_issues.csv` (69 rows) | Verified |
| Parquet / DuckDB native | Yes — zstd-compressed Parquet, one file per competition-season | Verified |
| Memory estimate | TBD — measure one season before bulk download | Pending |
| Redistribution | Permitted with attribution | Verified |

**Shot table key columns (52 total — from DATA_DICTIONARY.md):**
- `xg` — Noah Bair model value (blank for own goals and shots from own half)
- `q_` prefix columns — provider qualifiers (documented in `qualifier_dictionary.csv`)
- Coordinates: 0–100 scale, x=100 attacking end
- `is_big_chance` — drifts upward over years (definition creep — flag in analysis)

**Documented caveats:**
- xG is NULL for own goals and shots from the team's own half (correct behaviour per PRD §7.1)
- `is_big_chance` flag becomes more common over time — treat as unreliable for trend analysis
- `weather_code` has no documented meaning — ignore
- `birth_year_est` can be off by one — use with caution

**xG model benchmark (2015/16 PL, Man United):**  
See `reports/source_feasibility/xg_benchmark_1516.md` for full results.  
Summary: total xG differs by 0.5% (42.41 vs StatsBomb 42.20), per-shot xG is identical (0.098), per-match distributions are near-identical. Distribution shape differs in the 0.10–0.35 band — acceptable for season/match-level analysis; note in player-level reports.

**Risk assessment:**
| Risk | Severity | Mitigation |
|------|---------|-----------|
| xG model is untested/unbenchmarked | ~~Medium~~ **Low-Medium** | Benchmarked against StatsBomb 2015/16: aggregate agrees to 0.5%. Distribution shape caveat noted. |
| Event data source unnamed | Medium | Note in provenance; rights holders can request removal — author has email contact |
| v0.1.0 preview — may have breaking changes | Medium | Pin package version; keep raw Parquet files unchanged |
| 0 stars / 0 forks — low community scrutiny | Low-Medium | Validate key metrics against known match results before analysis |

---

### 1.2 Understat ⚠️ SECONDARY / CALIBRATION ONLY

| Attribute | Value | Confidence |
|-----------|-------|-----------|
| Website | https://understat.com/ | Known (site not reachable from dev container) |
| Data type | Shot-level, xG (Understat proprietary model) | Known |
| Licence | No official API; scraping only — ToS **not verified** | Unverified |
| xG model | Understat proprietary — never publicly documented | Known |
| Python package | `pip install understat` (async scraper wrapper, MIT licence on code) | Verified |
| PL coverage | 2014/15 – present (expected; not empirically verified) | Assumed |
| UCL / UEL | ❌ Not covered | Known |
| FA Cup / EFL Cup | ❌ Not covered | Known |
| Coordinate system | Unknown — not documented in any accessible source | Unverified |
| Rate limits | Unknown — not documented | Unverified |
| Redistribution | Unknown — scraping ToS not verified | Unverified |
| Smoke test | **Pending** — package install blocked in current environment | Pending |

**Key limitation:** Understat covers EPL, La Liga, Serie A, Bundesliga, Ligue 1, RFPL only.
No cup competitions or European football — cannot serve as a full coverage source for this project.

**Value as secondary source:** Provides an independent xG model for PL shots, enabling
calibration comparison between Noah Bair's model and Understat's model on the same shot population.
The two xG values must remain strictly separate columns and must never be merged or averaged.

---

### 1.3 StatsBomb Open Data ❌ SUPPLEMENTARY / SCHEMA REFERENCE ONLY

| Attribute | Value | Confidence |
|-----------|-------|-----------|
| Repository | https://github.com/statsbomb/open-data (now under hudl/) | Verified |
| Licence | CC BY-NC-SA 4.0 — non-commercial only, attribution required | Verified |
| xG model | StatsBomb 360 (where available) | Known |
| PL Man United coverage | Very limited — not suitable for 2017/18–2025/26 scope | Expected |
| Event richness | High (freeze frames, pressure, 360 data where available) | Known |

**Verdict:** Schema and logic reference only. Not a viable primary or secondary source for this project's PL scope.

---

## 2. Schema comparison (verified fields)

| Field | OpenPlay | Understat | StatsBomb |
|-------|----------|-----------|-----------|
| Match ID | Stable (matches table) | match_id | match_id (int) |
| Shot event ID | shots table | — | id (UUID) |
| xG field | `xg` (Noah Bair) | `xG` (Understat) | `shot.statsbomb_xg` |
| Coordinates | 0–100 × 0–100, x=100 attacking | Unknown | 0–120 × 0–80, varies |
| Outcome field | TBD — verify in shots table | TBD | `shot.outcome.name` |
| Penalty flag | TBD — verify qualifier columns | TBD | `shot.type.name == "Penalty"` |
| Player name/ID | players table (20,782 rows) | player_title | player.name / player.id |
| Assister | TBD — verify q_ qualifiers | TBD | pass.recipient (key pass) |
| Timestamp | TBD — verify in events table | minute | minute + second |
| Known gaps | ✅ known_gaps.csv (1,606 rows) | ❌ none | ❌ none |

---

## 3. Coverage matrix (verified)

| Competition | Seasons | OpenPlay | Understat | StatsBomb |
|-------------|---------|----------|-----------|-----------|
| Premier League | 2017/18–2025/26 | ✅ Confirmed | ✅ Expected | ❌ Insufficient |
| UCL | 2017/18–2025/26 | ✅ Confirmed (main phases) | ❌ Not covered | Partial |
| UEL | 2017/18–2025/26 | ✅ Confirmed (main phases) | ❌ Not covered | Partial |
| FA Cup | 2017/18–2025/26 | TBD — check coverage.csv | ❌ Not covered | ❌ |
| EFL Cup | 2017/18–2025/26 | TBD — check coverage.csv | ❌ Not covered | ❌ |

---

## 4. Licence summary

| Source | Licence | Commercial use | Attribution | Redistribution |
|--------|---------|---------------|-------------|---------------|
| OpenPlay | Custom attribution | ✅ Yes | "openplay (Noah Bair)" + link | ✅ Yes |
| Understat | Unknown (scraping ToS) | ⚠️ Unknown | ⚠️ Unknown | ⚠️ Unknown |
| StatsBomb Open | CC BY-NC-SA 4.0 | ❌ No | Yes — StatsBomb logo | Non-commercial only |

---

## 5. Recommendation

**Primary source: OpenPlay**

Rationale:
- Full PL coverage 2017/18–2025/26 confirmed
- UCL and UEL confirmed (main phases)
- Clean attribution-only licence, any use permitted
- Parquet + DuckDB native — ideal for this stack
- Known-gaps register built in (1,606 documented gaps)
- Shot table has 52 columns including coordinates and xG on every eligible shot

**Validation source: Understat** (pending smoke test and ToS review)
- Independent xG model for PL shot calibration
- Must be treated as a separate model — never merge xG values

**Reference only: StatsBomb Open Data**

---

## 6. Remaining actions before Phase 1

- [ ] Download one PL season from OpenPlay; measure file size and memory footprint
- [ ] Inspect `coverage.csv` for FA Cup and EFL Cup coverage
- [ ] Read `qualifier_dictionary.csv` to map q_ columns to canonical shot fields
- [ ] Confirm xG NULL handling matches PRD §7.1 (own goals, shots from own half)
- [ ] Run Understat smoke test; verify ToS permits automated access
- [ ] Verify manager spell exact dates against official sources
- [ ] Product owner sign-off on source selection
