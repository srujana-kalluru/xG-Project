# Decision Memo — Phase 0

**Date:** 2026-11-29  
**Author:** Phase 0 agent  
**Status:** DRAFT — awaiting product owner review

---

## Purpose

Summarise Phase 0 findings and recommend whether to proceed to Phase 1, and with which data source as the primary.

---

## Findings summary

### Environment

- Python 3.13.18 is installed (exceeds the PRD minimum of 3.11+).
- Core analytical packages (pandas, numpy) are available; the full stack (duckdb, pyarrow, streamlit, plotly, scipy, statsmodels) must be installed via virtual environment.
- ~60 GB disk is available in this container. Target Windows machine specs must be verified separately (PRD §10.1).
- No GPU dependencies are needed at this stage.

### Data sources

All three candidate sources (OpenPlay, Understat, StatsBomb Open Data) are identified and partially documented. **Empirical inspection has not yet been completed.** Key unknowns:

- OpenPlay: licence, actual PL season coverage, xG field name, coordinate system.
- Understat: scraping ToS, season coverage, field schema.
- StatsBomb Open: confirmed non-commercial licence; PL coverage is expected to be insufficient for the full 2017/18–2025/26 scope.

### Coverage register

An initial coverage register (`reports/coverage_register.csv`) has been seeded with expected Premier League match counts (38 per season). Available match counts for all sources are listed as TBD pending inspection.

---

## Recommended primary source

**OpenPlay** (pending verification).

Rationale: direct shot-level event data with xG and coordinates; designed for programmatic access; most likely to cover the required PL seasons. Understat should be retained as an independent xG validation source.

**Fallback:** If OpenPlay PL coverage is materially incomplete or its licence is unacceptable, evaluate Understat as primary.

---

## Open questions requiring product-owner input

1. Is the licence of the primary source acceptable for this project's intended use?
2. If coverage for any competition/season is missing, should that gap be noted in the register and analysis scoped accordingly, or should a secondary source fill it?
3. Which peer clubs should be highlighted by default in the Premier League benchmark view?
4. What is the target Windows machine's Python version and available disk space?

---

## Recommendation

> **Proceed to Phase 1 only after the product owner reviews this memo and the source feasibility report, and explicitly approves the data source selection.**

Phase 1 work: create the full repository skeleton, install confirmed packages, download one sample season from the approved source, and produce the first ingestion test.

---

## Next steps (pending approval)

| Step | Owner | Prerequisite |
|------|-------|-------------|
| Inspect OpenPlay repo (licence, schema, coverage sample) | Developer | Phase 0 approval |
| Inspect Understat access (ToS, schema sample) | Developer | Phase 0 approval |
| Record findings in source_feasibility.md | Developer | Inspection complete |
| Update coverage_register.csv with real counts | Developer | Inspection complete |
| Confirm Python stack on Windows target machine | Developer | Physical access to target |
| Product owner sign-off on source selection | Product owner | Updated feasibility report |
