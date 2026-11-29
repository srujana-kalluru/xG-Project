# Environment Report — Phase 0

**Generated:** 2026-11-29  
**Purpose:** Document the runtime environment before committing to any bulk extraction or build work.

---

## 1. Python

| Item | Value |
|------|-------|
| Python version | 3.13.18 |
| pip version | 24.0 |
| Minimum required (PRD) | 3.11+ |
| Status | ✅ Compatible |

## 2. Git

| Item | Value |
|------|-------|
| git version | 2.43.0 |
| Status | ✅ Available |

## 3. Pre-installed packages

| Package | Version | PRD requirement |
|---------|---------|----------------|
| pandas | 3.0.5 | ✅ |
| numpy | 2.5.3 | ✅ |
| pytest | 9.1.1 | ✅ |
| requests | 2.34.2 | ✅ |

## 4. Missing packages (must be installed in virtual environment)

The following packages from `requirements.txt` are **not** pre-installed and require installation:

| Package | Purpose |
|---------|---------|
| pyarrow | Parquet storage |
| duckdb | Analytical queries |
| scipy | Statistical analysis |
| statsmodels | Regression / modelling |
| plotly | Interactive charts |
| streamlit | Dashboard |
| jupyterlab | Notebooks |
| ipykernel | Jupyter kernel |
| python-dotenv | Config secrets |
| pydantic | Schema validation |

**Installation command:**
```
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\Activate.ps1  # Windows PowerShell
pip install --upgrade pip
pip install -r requirements.txt
```

> Do not pin versions until package compatibility is confirmed on the target Windows machine (PRD §10.1).

## 5. Disk and memory

| Item | Value |
|------|-------|
| Disk available | ~60 GB free (dev container) |
| Target machine (PRD) | Windows laptop, 16 GB RAM, Intel Core Ultra, NVIDIA RTX GPU |
| GPU required now? | No — data engineering phase only |

> Verify disk and RAM on the target Windows machine using the PowerShell commands in PRD §10.1 before bulk extraction.

## 6. Prerequisites checklist

- [ ] Python 3.11+ on target Windows machine
- [ ] Git installed and configured
- [ ] VS Code + Python + Jupyter extensions installed
- [ ] Virtual environment created and packages installed
- [ ] Private GitHub repository created (optional but recommended)
- [ ] `.env` file excluded from Git (confirmed in `.gitignore`)

## 7. Risks

| Risk | Mitigation |
|------|-----------|
| Package version conflicts on Windows | Pin versions after confirming on target machine |
| DuckDB / PyArrow Windows wheel availability | Verify pip install succeeds on target before Phase 1 |
| Memory limit for large Parquet loads | Use chunked reads and DuckDB predicate pushdown (PRD §9.2) |
