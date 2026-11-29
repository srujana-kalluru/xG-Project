# Manchester United — Attacking Performance & xG Analytics

Shot-level xG, finishing, game state, shot location, player and manager analysis.  
Seasons 2017/18 – 2025/26 · Primary competition: Premier League.

> **Current phase: Phase 0 — Feasibility**  
> Do not proceed to Phase 1 until the product owner reviews `reports/decision_memo.md` and approves the data-source selection.

---

## Project structure

```
xG-Project/
├── config/
│   ├── sources.yaml            # Data-source registry
│   ├── competitions.yaml       # Competition priority and coverage
│   └── manager_spells.csv      # Provisional manager spells (verify dates)
├── data/
│   ├── raw/                    # Raw downloads — git-ignored; never modified
│   ├── staged/                 # Source-validated, lightly cleaned
│   ├── curated/                # Canonical shot fact table (Parquet)
│   ├── exports/                # Filtered exports for analysis/presentation
│   └── db/                     # DuckDB analytical database (git-ignored if large)
├── notebooks/                  # Jupyter notebooks for exploration
├── src/
│   ├── ingestion/              # Download, provenance logging, coverage register
│   ├── staging/                # Source-to-staged transformations
│   ├── transformations/        # Game-state, spatial, manager attribution
│   ├── metrics/                # Canonical metric definitions and computations
│   ├── validation/             # Schema checks, data-quality reports
│   └── visualization/          # Chart helpers (not dashboard code)
├── app/
│   └── streamlit_app.py        # Interactive dashboard (Phase 5+)
├── reports/
│   ├── environment_report.md   # Phase 0: environment check
│   ├── source_feasibility.md   # Phase 0: source comparison and recommendation
│   ├── decision_memo.md        # Phase 0: go/no-go recommendation
│   ├── coverage_register.csv   # Expected vs available match counts
│   ├── source_feasibility/     # Detailed per-source inspection notes
│   └── data_quality/           # Per-run quality reports and provenance log
└── tests/
    ├── unit/                   # Fast, dependency-free unit tests
    ├── integration/             # Tests requiring sample data
    └── fixtures/                # Shared test data
```

---

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Linux / macOS
# .venv\Scripts\Activate.ps1    # Windows PowerShell
pip install --upgrade pip
pip install -r requirements.txt
```

> Pin package versions in `requirements.txt` after confirming compatibility on the target machine.

Verify installation:

```bash
python -c "import pandas, numpy, duckdb, pyarrow, streamlit; print('Core dependencies OK')"
python -m pytest tests/unit/
```

---

## Running tests

```bash
python -m pytest tests/unit/ -v
```

---

## Key design decisions

| Principle | Implementation |
|-----------|---------------|
| Correctness before breadth | Phase 0 produces feasibility findings only; no bulk extraction |
| Provenance first | Every raw acquisition logged via `src/ingestion/provenance.py` |
| Provider xG values kept separate | OpenPlay and Understat xG are never merged or averaged |
| Game state reconstructed per shot | Uses full goal-event sequence; not final score |
| Exposure-adjusted rates | xG/90 by game state accounts for time spent in each state |
| Coverage register | Explicit gap tracking; no silent omissions |
| Raw data not committed | `data/raw/` and `data/db/analytics.duckdb` are git-ignored |

---

## Metric definitions

See `src/metrics/definitions.py` and PRD Appendix B.

| Metric | Definition |
|--------|-----------|
| xG | Sum of provider-assigned expected-goal values |
| xG/shot | Total xG ÷ shots with valid xG (report missing-xG coverage) |
| Goals − xG | Actual goals minus sum of xG for the same population |
| Conversion rate | Eligible goals ÷ eligible shots |
| xG/90 | Total xG ÷ minutes exposed × 90 |
| Game-state xG/90 | xG in state ÷ minutes in state × 90 |
| Brier score | Mean((p − y)²) |
| HHI | Sum of squared player shares of a team output |

---

## Manager spells

Provisional spells are in `config/manager_spells.csv`.  
**Verify exact appointment/exit dates before any managerial analysis.**  
Manager attribution is match-specific, not season-level.

---

## Phase roadmap

| Phase | Description | Status |
|-------|-------------|--------|
| 0 | Feasibility: environment, source inspection, skeleton | **In progress** |
| 1 | Foundation: confirmed config, source registry | Pending approval |
| 2 | Ingestion: incremental extraction, coverage register | Pending |
| 3 | Canonical model: shot table, dimensions, DuckDB | Pending |
| 4 | Analytical engine: game state, exposure, metrics | Pending |
| 5 | Analysis & dashboard: notebooks, Streamlit | Pending |
| 6 | Hardening: PL benchmark, uncertainty, reproducible release | Pending |

---

## Licence and data rights

This repository contains **code only**. Raw data files are not committed.  
Consult `reports/source_feasibility.md` for each source's licence terms before downloading data.
