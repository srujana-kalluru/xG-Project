# Source Feasibility Report — Phase 0

**Generated:** 2026-11-29  
**Status:** DRAFT — awaiting empirical inspection of each source  
**Decision required:** Choose primary source before Phase 1

---

> **Note:** This report records current knowledge and known gaps.  
> Fields marked **[VERIFY]** require direct inspection of the repository or website.  
> Do not begin bulk extraction until this report is signed off.

---

## 1. Candidate sources

### 1.1 OpenPlay (Primary candidate)

| Attribute | Value |
|-----------|-------|
| Repository | https://github.com/nlbair/openplay |
| Data type | Event-level, shot-level, xG |
| Licence | **[VERIFY]** — inspect repo LICENSE file |
| xG model | **[VERIFY]** — provider name and version |
| Access method | pip install / clone **[VERIFY]** |
| Package stability | **[VERIFY]** — check release status, open issues |
| PL coverage | **[VERIFY]** — empirically confirm seasons 2017/18–2025/26 |
| UCL / UEL coverage | **[VERIFY]** |
| Shot outcome granularity | **[VERIFY]** — goal / saved / blocked / off-target |
| xG field present | **[VERIFY]** |
| Coordinates | **[VERIFY]** — system, dimensions, direction normalisation |
| Player / team IDs | **[VERIFY]** — stable across seasons? |
| Assisters | **[VERIFY]** |
| Memory (sample size) | **[VERIFY]** — measure one season download |
| Redistribution allowed | **[VERIFY]** |

**Assessment:** Preferred candidate per PRD §4.1. Full inspection required before confirming.

---

### 1.2 Understat (Secondary / validation source)

| Attribute | Value |
|-----------|-------|
| Website | https://understat.com/ |
| Data type | Shot-level, xG (Understat proprietary model) |
| Licence | **[VERIFY]** — scraping terms of service |
| xG model | Understat proprietary — **must remain separate** from OpenPlay xG |
| Access method | Web scraping / xGTables archive **[VERIFY]** |
| PL coverage | Likely 2014/15–present **[VERIFY]** |
| UCL / UEL coverage | Limited **[VERIFY]** |
| Shot outcome granularity | **[VERIFY]** |
| Coordinates | **[VERIFY]** |
| Player / team IDs | **[VERIFY]** — name matching risk across seasons |
| Redistribution allowed | **[VERIFY]** |

**Assessment:** Useful as an independent xG model for calibration comparison. xG values must never be merged or averaged with OpenPlay xG.

---

### 1.3 StatsBomb Open Data (Supplementary)

| Attribute | Value |
|-----------|-------|
| Repository | https://github.com/statsbomb/open-data |
| Licence | CC BY-NC-SA 4.0 — **non-commercial only** |
| xG model | StatsBomb 360 (where available) |
| Access method | statsbombpy / direct clone |
| PL Man United coverage | Very limited — **[VERIFY]** specific competitions and seasons |
| UCL coverage | Some seasons — **[VERIFY]** |
| Shot event richness | High (freeze frames, pressure, 360 data) |
| Redistribution allowed | Non-commercial only; attribution required |

**Assessment:** Schema and logic reference, not a primary coverage source for 2017/18–2025/26 PL.

---

## 2. Schema comparison

> To be completed after empirical inspection.

| Field | OpenPlay | Understat | StatsBomb |
|-------|----------|-----------|-----------|
| Match ID | **[VERIFY]** | **[VERIFY]** | match_id (int) |
| Shot event ID | **[VERIFY]** | **[VERIFY]** | id (UUID) |
| xG field name | **[VERIFY]** | xG | shot.statsbomb_xg |
| Coordinates | **[VERIFY]** | **[VERIFY]** | location [x, y] |
| Outcome field | **[VERIFY]** | **[VERIFY]** | shot.outcome.name |
| Penalty flag | **[VERIFY]** | **[VERIFY]** | shot.type.name == "Penalty" |
| Player name | **[VERIFY]** | player_title | player.name |
| Assister | **[VERIFY]** | **[VERIFY]** | pass.recipient (key pass) |
| Timestamp | **[VERIFY]** | **[VERIFY]** | minute + second |

---

## 3. Coverage matrix

> To be completed after source inspection. See `reports/coverage_register.csv` for full detail.

| Competition | Seasons | OpenPlay | Understat | StatsBomb |
|-------------|---------|----------|-----------|-----------|
| Premier League | 2017/18–2025/26 | **[VERIFY]** | Likely full | Very limited |
| UCL | 2017/18–2025/26 | **[VERIFY]** | Limited | Some |
| UEL | 2017/18–2025/26 | **[VERIFY]** | Limited | Some |
| FA Cup | 2017/18–2025/26 | **[VERIFY]** | Unknown | Unknown |
| EFL Cup | 2017/18–2025/26 | **[VERIFY]** | Unknown | Unknown |

---

## 4. Licence summary

| Source | Licence | Commercial use | Attribution required | Redistribution |
|--------|---------|---------------|---------------------|---------------|
| OpenPlay | **[VERIFY]** | **[VERIFY]** | **[VERIFY]** | **[VERIFY]** |
| Understat | **[VERIFY — scraping ToS]** | **[VERIFY]** | **[VERIFY]** | **[VERIFY]** |
| StatsBomb Open | CC BY-NC-SA 4.0 | No | Yes | Non-commercial only |

---

## 5. Recommendation (preliminary)

**Primary source:** OpenPlay — pending licence, coverage and schema verification.  
**Validation source:** Understat — independent xG model for calibration checks; keep xG values strictly separate.  
**Supplementary:** StatsBomb Open Data — schema reference only; PL coverage insufficient for primary analysis.

**Decision gate:** Do not begin Phase 1 ingestion until:
1. Licence of primary source is confirmed and acceptable.
2. PL coverage for all 9 seasons is verified empirically (not assumed from docs).
3. xG field, outcome field and coordinate system are inspected against sample records.
4. Memory and storage requirements for one full season are measured.

---

## 6. Risks and mitigations

| Risk | Likelihood | Mitigation |
|------|-----------|-----------|
| OpenPlay PL coverage < 9 seasons | Medium | Use Understat as primary if coverage is fuller |
| Understat scraping ToS prohibits automated access | Medium | Use xGTables archive; check terms carefully |
| xG values not available for all shots | High | Record missing-xG rates; never zero-fill |
| Player/team IDs unstable across seasons | Medium | Build canonical player dimension with alias table |
| Coordinate systems differ between sources | High | Inspect and document per source; normalise only after validation |
