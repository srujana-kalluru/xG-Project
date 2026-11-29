# Decision Memo — Phase 0

**Date:** 2026-11-29  
**Updated:** 2026-11-29 (post live source inspection)  
**Status:** READY FOR REVIEW — awaiting product owner sign-off  

---

## Purpose

Summarise Phase 0 findings and recommend whether to proceed to Phase 1, and with which data source as the primary.

---

## Summary of findings

### Environment

- Python 3.13.18 installed (exceeds PRD minimum 3.11+). Git 2.43.0 available.
- Core packages (pandas 3.0.5, numpy 2.5.3, pytest 9.1.1, requests 2.34.2) pre-installed.
- Full analytical stack (duckdb, pyarrow, streamlit, plotly, scipy, statsmodels) must be installed via virtual environment using `requirements.txt`.
- ~60 GB disk available in this container. Target Windows machine specs must be verified with PRD §10.1 commands before bulk extraction.

### Data sources — live inspection results

#### OpenPlay (https://github.com/nlbair/openplay)

All major unknowns from the initial feasibility assessment are now resolved:

| Question | Answer |
|----------|--------|
| Licence | Attribution-only, any purpose including commercial ✅ |
| xG model | Noah Bair's own model (not a licensed provider) |
| Event data source | Collected from public match pages (source unnamed) |
| PL 2017/18–2025/26 | Fully covered ✅ |
| UCL / UEL | Covered (main phases, no qualifiers) ✅ |
| Coordinate system | 0–100 × 0–100, x=100 attacking — documented ✅ |
| Known-gaps register | Yes — known_gaps.csv (1,606 rows) ✅ |
| Format | Parquet + zstd, DuckDB-native ✅ |
| Package status | v0.1.0 preview — 5 commits, 0 stars ⚠️ |

The xG model risk has been substantially mitigated by an empirical benchmark: OpenPlay's `openplay_xg_v1` was compared against StatsBomb for 2015/16 PL Man United shots (the one overlapping season). Total xG agreed to within 0.5% (42.41 vs 42.20), per-shot xG was identical (0.098), and per-match distributions were near-identical. A distribution-shape caveat applies at the shot level in the 0.10–0.35 band. See `reports/source_feasibility/xg_benchmark_1516.md` for full results.

#### Understat (https://understat.com/)

Site and docs were unreachable from the development container. Confirmed from the Python wrapper repo:
- `pip install understat` — async scraper, MIT licence on the code
- Covers EPL and four other European leagues; **no cup competitions, no European football**
- xG model is proprietary and undocumented publicly
- ToS for scraping is unverified — must be checked before any bulk extraction
- Smoke test is pending (requires `pip install understat` on target machine)

#### StatsBomb Open Data

CC BY-NC-SA 4.0 (non-commercial only). Repo appears to have moved to `hudl/open-data`. PL coverage is insufficient for this project's 2017/18–2025/26 scope. Retained as schema/logic reference only.

---

## Recommendation

### Primary source: OpenPlay ✅

**Proceed with OpenPlay as the primary data source.**

The licence is clean, the format is ideal for the stack, PL and European coverage are confirmed, and the built-in known-gaps register directly satisfies the PRD's coverage-register requirement. The xG model is the main open question — it is a custom model by a single author without public benchmarking — but this is a known and manageable risk.

### Validation source: Understat ⚠️ (pending ToS review)

Retain Understat as the independent xG calibration source for PL shots, but only after:
1. Confirming the ToS permits automated access
2. Running the smoke test to verify the scraper works and returns the expected schema

### Reference only: StatsBomb Open Data

Schema and logic cross-check; no PL data extraction planned.

---

## Open questions for product owner

1. **xG model risk:** ~~Untested~~ **Empirically benchmarked** against StatsBomb 2015/16 — aggregate agrees to 0.5%. Distribution-shape caveat at the shot level documented in benchmark report. Risk reduced to Low-Medium. Remaining question: is 2015/16 a sufficient proxy for 2017/18–2025/26?
2. **Understat ToS:** If scraping is not permitted, we lose the independent calibration source. Is that acceptable, or should we seek a licenced secondary source?
3. **OpenPlay event data provenance:** The underlying match events are sourced from "public match pages" (source unnamed). Is this provenance acceptable for this project's intended use?
4. **Cup competitions:** OpenPlay's FA Cup and EFL Cup coverage is unverified — needs `coverage.csv` inspection. If those competitions are not covered, should they be dropped from scope for this release?
5. **Peer clubs for PL benchmark:** Which clubs should appear by default in the Premier League benchmark view?

---

## Go / no-go recommendation

**GO — proceed to Phase 1 with OpenPlay as primary source**, subject to product owner sign-off on the xG model risk and provenance question above.

Phase 1 scope:
1. Install confirmed Python stack on target machine
2. Download one PL season from OpenPlay; measure file size and memory
3. Inspect `coverage.csv`, `qualifier_dictionary.csv`, `known_gaps.csv`
4. Run Understat smoke test; check ToS
5. Update canonical schema to match actual OpenPlay field names
6. Build first ingestion test with provenance logging

**Stop here and return findings. Do not begin bulk extraction until Phase 0 is signed off.**
