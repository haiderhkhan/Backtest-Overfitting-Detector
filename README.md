<div align="center">

```
╔══════════════════════════════════════════════════════════════════╗
║                                                                    ║
║              B A C K T E S T   O V E R F I T T I N G              ║
║                                                                    ║
║                        D E T E C T O R                             ║
║                                                                    ║
║        Statistical honesty for PSX long-short factor models        ║
║                                                                    ║
╚══════════════════════════════════════════════════════════════════╝
```

<br>

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Status](https://img.shields.io/badge/Status-Working-2e7d32?style=for-the-badge)

<br>

**2 SQLite tables · 3 independent validation checks · Zero unvalidated Sharpe ratios**

*Built for PSX long-short factor models (value, momentum, size, quality) · Lahore, Pakistan*

---

</div>

## 🔎 Code Knowledge Graph

Explore this repo's structure as an interactive graph: [View live graph](https://haiderhkhan.github.io/Backtest-Overfitting-Detector/)

---

## 🤔 Wait... What Is This?

You tested 200 versions of a momentum strategy. One of them posted a Sharpe ratio of 2.1. Is it good, or did you just get lucky 200 times in a row and only remembered the win?

**This module is the thing that answers that question for you** — not with a gut feeling, but with three statistical tests from peer-reviewed finance papers, run against a permanent log of *every single backtest you ever ran*, not just the one you're proud of.

> **The golden rule:** if you tried more than one thing, the winner's raw Sharpe ratio is a lie until it's survived DSR, PBO, and walk-forward. No exceptions. No "just this once."

---

## 🏗️ Architecture — The 30-Second Version

```
┌───────────────────────────────────────────────────────────┐
│                     BACKTEST ENGINE                         │
│              (weekly log returns · engine/)                 │
└───────────────────────────┬───────────────────────────────┘
                             │
                      📒 trial_log.py
                             │
           ┌─────────────────┼─────────────────┐
           │                 │                 │
     ┌─────▼─────┐    ┌─────▼─────┐    ┌─────▼─────┐
     │ Deflated   │    │   PBO /    │    │   Walk-    │
     │  Sharpe    │    │   CSCV     │    │  Forward   │
     │ (selection │    │ (does the  │    │ (does it   │
     │   bias)    │    │  winner    │    │  survive   │
     │            │    │  hold up?) │    │   time?)   │
     └─────┬─────┘    └─────┬─────┘    └─────┬─────┘
           │                 │                 │
           └─────────────────┼─────────────────┘
                             │
                     ┌───────▼───────┐
                     │  Health Report │
                     │   (report.py)  │
                     └───────┬───────┘
                             │
               Web page · Streamlit dashboard
```

Full interfaces and the exact data schema: [`ARCHITECTURE.md`](./ARCHITECTURE.md).

---

## 🕵️ The Four Checks

They log, they grade, they never let a flattering number slide.

| Check | Role | What It Does | What It Will Never Do |
|:---:|:---|:---|:---|
| 📒 **Trial Log** | The Record Keeper | Logs every backtest run — good, bad, or embarrassing | Let you "forget" a trial happened |
| 📉 **Deflated Sharpe** | The Skeptic | Corrects your best Sharpe ratio for how many times you looked | Let a flattering number go unchallenged |
| 🔀 **PBO / CSCV** | The Cross-Examiner | Checks whether your in-sample winner would've won blind | Trust a strategy that only wins once |
| ⏳ **Walk-Forward** | The Time Traveler | Rolls forward through real history to catch performance decay | Judge a strategy by one lucky period |

### Reproducibility, by design
Every trial is logged with its exact factors, params, and date range before a single stat is trusted. Each logged run gets a new random `trial_id` (a UUID), so running the same inputs again adds a new row and never overwrites an old one. No re-running a backtest five different ways until the log "agrees" with you.

---

## 🔥 Feature Highlights

<table>
<tr>
<td width="50%">

### 📒 Full Trial Ledger
Every backtest — full factor combo, single parameter tweak, rebalancing change — gets a permanent row in SQLite. This is what makes "how many times did you try?" a fact, not a guess.

### 🧮 Two-Table Data Contract
`trials` holds the summary card. `trial_returns` holds the raw weekly log-return series. Defined *before* the backtest engine exists, so the engine has to conform to it.

### 🎯 Papers, Not Vibes
DSR and PBO are implemented straight from Bailey & López de Prado's original papers — not a black-box "overfitting score" pulled from nowhere.

</td>
<td width="50%">

### 🚦 Configurable Thresholds
Green / yellow / red cutoffs for PBO, DSR, and walk-forward decay are parameters, not hardcoded law — tune them per strategy class if you need to.

### 📦 Dashboard-Ready JSON
`report.py` outputs one flat, `json.dumps()`-friendly object. Zero custom serialization logic needed on the Streamlit side.

### 🗄️ Local-First
SQLite, file-based, no server to run. Schema simple enough to migrate to Postgres later without a redesign.

</td>
</tr>
</table>

---

## 🧬 The Stack

```
Language:     Python 3.11+
Core libs:    numpy, pandas, scipy.stats, itertools
Storage:      SQLite (local-first, zero-config)
Methods:      Deflated Sharpe Ratio (Bailey & López de Prado, 2014)
              Probability of Backtest Overfitting / CSCV (Bailey et al., 2017)
Web page:     React + TypeScript, served by a read-only FastAPI server
Dashboard:    Streamlit "Backtest Health" panel
Coverage:     PSX long-short factor portfolios (value, momentum, size, quality)
Philosophy:   "Compute the doubt deterministically. Never let a lucky number pass unchecked."
```

---

## 🚀 Getting Started

### Prerequisites

```bash
python >= 3.11
```

### Installation

```bash
git clone https://github.com/haiderhkhan/Backtest-Overfitting-Detector.git
cd Backtest-Overfitting-Detector
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Quick start

`weekly_log_returns` is a `pd.Series` of weekly log returns with a
`DatetimeIndex`. Every function takes an optional `db_path` (default
`trials.db`, created fresh on first use).

```python
from overfitting_detector import (
    log_trial, get_all_trials, get_trial_returns, get_returns_matrix,
    get_dsr_inputs, deflated_sharpe_ratio, compute_pbo,
    walk_forward_validate, generate_health_report,
)

# 1. Log EVERY run, not just the winner. Stats are computed for you.
trial_id = log_trial(
    {"factors": ["momentum", "value"], "params": {"lookback_weeks": 26},
     "risk_free_rate": 0.0, "tag": "round1_finalists"},
    weekly_log_returns,
)

# 2. Deflated Sharpe. get_dsr_inputs() returns per-period Sharpes — the
#    unit DSR needs — so you never convert by hand.
dsr = deflated_sharpe_ratio(
    get_trial_returns(trial_id),
    **get_dsr_inputs(tag="round1_finalists"),
)

# 3. PBO across the whole tagged comparison set.
finalists = get_all_trials(tag="round1_finalists")
overfit = compute_pbo(get_returns_matrix(finalists["trial_id"].tolist()), num_partitions=16)

# 4. Walk-forward decay through time.
decay = walk_forward_validate(
    get_trial_returns(trial_id), train_window="3Y", test_window="6M", step="6M"
)

# 5. One JSON-safe report for the dashboard.
health = generate_health_report(dsr, overfit, decay)
print(health["overall"]["verdict"])
```

Or do steps 2 to 5 in one call. It takes the trial with the highest Sharpe
in the tag as the winner:

```python
from overfitting_detector import report_for_tag

health = report_for_tag("round1_finalists", "trials.db")
```

Run `python example.py` for a full end-to-end demo on synthetic data, and
`python -m pytest` for the test suite.

### Real PSX data

```bash
cp .env.example .env                      # add your PSXDATA_API_KEY
python examples/real_psx_run.py          # fetches + caches, sweeps 256 momentum + value configs, prints the report
PSX_OFFLINE=1 python examples/real_psx_run.py   # re-run from cache, no network
```

### Web page

One page for two readers: a plain verdict on top for anyone, and all the detail
in tabs below. It needs Python and [Node.js](https://nodejs.org/) 22.13 or
newer. In PowerShell, from the project folder:

```powershell
# once, and again after you pull new code
pip install -r requirements-dev.txt
cd web
npm install
npm run build
cd ..

# every time
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Then open <http://127.0.0.1:8000>. `Ctrl+C` stops the server.

The page opens the newest complete tag in the trial log, `data/psx_trials.db`.
A 256-trial tag takes about 30 seconds the first time, then it comes from
memory. The server only ever reads the log, and it only answers your own
computer.

The log is not in this repo, so a fresh clone opens on the saved example, and
the page says so. It is a real report, just not a live one.

Under the three cards you can move the cutoffs and see what each check would
then say. That is what-if only: the verdict never changes. The open tab is part
of the address, so <http://127.0.0.1:8000/#pbo> opens the PBO tab.

To read another log, name it before you start the server:

```powershell
$env:BOD_DB_PATH = "D:\backup\psx_trials.db"
```

To change the page itself, use two windows and open <http://localhost:5173>.
Your edits show up at once:

```powershell
uvicorn api.main:app --host 127.0.0.1 --port 8000    # window 1
cd web; npm run dev                                  # window 2
```

Tests: `python -m pytest` for the Python side, `npm test` in `web/` for the page.

### Dashboard

The Streamlit version. It has the same cutoff sliders, in the sidebar.

```bash
pip install -r requirements-dev.txt       # adds streamlit
streamlit run dashboard/health_app.py
```

Pick a tag and the dashboard builds its Health Report live from the trial log,
`data/psx_trials.db`. A 256-trial tag takes about 30 seconds the first time.
It opens the log read-only: it never logs a trial, runs a sweep, or fetches
prices.

The log is not in this repo, so a fresh clone has nothing to show live until
you run the sweep above. Until then, pick "Saved file" in the sidebar to open
the saved report that ships with the repo.

Before trusting any of it, read [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

---

## 📁 Project Structure

```
Backtest-Overfitting-Detector/
├── 📂 overfitting_detector/
│   ├── 📄 metrics.py            # Shared Sharpe (per-period vs annualized) + drawdown
│   ├── 📄 trial_log.py         # SQLite-backed logger for every backtest run
│   ├── 📄 deflated_sharpe.py    # DSR calculation
│   ├── 📄 pbo.py                # CSCV-based PBO calculation
│   ├── 📄 walk_forward.py       # Rolling window validator + decay metric
│   ├── 📄 report.py              # Aggregates everything into a Health Report
│   ├── 📄 pipeline.py            # report_for_tag(): one tag in the log -> its Health Report
│   └── 📂 tests/
├── 📄 example.py                 # End-to-end demo on synthetic data
├── 📂 data/                      # psxdata client, parquet cache, universe.yaml, weekly returns
├── 📂 engine/                    # crude momentum engine + parameter sweep
├── 📂 examples/real_psx_run.py   # real PSX data -> sweep -> detector
├── 📂 dashboard/health_app.py    # Streamlit "Backtest Health" dashboard, read-only
├── 📂 api/                       # read-only web server (FastAPI) behind the web page
├── 📂 web/                       # the web page: React + TypeScript
├── 📂 docs/LIMITATIONS.md        # why every number is an upper bound
├── 📄 ARCHITECTURE.md            # Full system design + data contract
├── 📄 PRD.md · rules.md · phases.md · memory.md   # planning + continuity
├── 📄 trial_log.md               # Design doc per module ─┐
├── 📄 deflated_sharpe.md         #                        │
├── 📄 pbo.md                     #                        │
├── 📄 walk_forward.md            #                        │
├── 📄 report.md                  #                        ┘
└── 📄 README.md                  # You are here 👋
```

---

## 🚦 Metrics & Thresholds

| Metric | 🟢 Green | 🟡 Yellow | 🔴 Red |
|:---:|:---:|:---:|:---:|
| PBO | < 0.20 | 0.20 – 0.40 | > 0.40 |
| DSR (probability skill is genuine) | > 0.95 | 0.50 – 0.95 | < 0.50 |
| Walk-forward decay ratio | > 0.70 | 0.40 – 0.70 | < 0.40 |

Defaults, not law — override via the `thresholds` argument of `generate_health_report()`.

---

## 🧭 Roadmap

- [x] Define the two-table data contract
- [x] Write the full architecture doc
- [x] Write per-module design docs
- [x] `trial_log.py` + tests
- [x] `deflated_sharpe.py` + tests
- [x] `pbo.py` + tests
- [x] `walk_forward.py` + tests
- [x] `report.py` + tests
- [x] End-to-end example on synthetic data
- [x] Wire up a real PSX momentum engine (crude) — see docs/LIMITATIONS.md
- [x] Streamlit "Backtest Health" dashboard panel
- [x] Web page: React on a read-only Python server

---

## 🧠 Philosophy

```
┌───────────────────────────────────────────────────────────┐
│                                                             │
│   "A backtest that looks great after one try means nothing. │
│    A backtest that survives DSR, PBO, and walk-forward —    │
│    after losing honestly along the way, too —               │
│    is the only kind worth trusting your capital to."        │
│                                                             │
│              — Backtest Overfitting Detector, design log    │
│                                                             │
└───────────────────────────────────────────────────────────┘
```

This isn't a strategy generator. It's a lie detector for the strategies you already built — and the whole point of building it from scratch is to actually understand *why* a backtest can lie to you, not just install a package that says it can't.

---

## 📚 Grounded In

- Bailey, D. H., & López de Prado, M. (2014). *The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality.* Journal of Portfolio Management.
- Bailey, D. H., Borwein, J., López de Prado, M., & Zhu, Q. J. (2017). *The Probability of Backtest Overfitting.* Journal of Computational Finance.

---

<div align="center">

### Built with ☕ and stubbornness in Lahore, Pakistan

<br>

![Made with Python](https://img.shields.io/badge/Made%20with-Python-blue?style=flat-square&logo=python)
![Made with Pandas](https://img.shields.io/badge/Made%20with-Pandas-150458?style=flat-square&logo=pandas)
![No Shortcuts](https://img.shields.io/badge/Selection%20Bias-Not%20Today-red?style=flat-square)

<br>

*If this saved a strategy from shipping on a lucky backtest, give it a ⭐*

*If it didn't, at least you found out before your capital did.*

</div>
