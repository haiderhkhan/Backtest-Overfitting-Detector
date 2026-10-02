# Backtest Overfitting Detector

A small Python module that answers one question about a backtest:
**"How much should I trust this result?"**

Built for the PSX multi-factor alpha model (value, momentum, size, quality).
It sits between the backtest engine and the dashboard.

## The problem
If you test 50 versions of a strategy and show only the best one, that
"best" result is partly luck. This module measures how much.

## What it does
| Tool | Plain meaning |
|---|---|
| Trial log | Records every backtest ever run, not just the winner |
| Deflated Sharpe Ratio (DSR) | Sharpe ratio, corrected for how many things you tried |
| PBO (Probability of Backtest Overfitting) | Chance your "best" strategy is just the luckiest one |
| Walk-forward validation | Does performance hold up on data the strategy never saw? |
| Health Report | One summary with green / yellow / red per metric |

## Status
Docs phase. No code yet.

## Stack
Python 3.11+, numpy, pandas, scipy, SQLite. No paid APIs.

## Papers
- Bailey & López de Prado (2014), *The Deflated Sharpe Ratio*
- Bailey, Borwein, López de Prado, Zhu (2017), *The Probability of Backtest Overfitting*

## Docs
- [ARCHITECTURE.md](docs/ARCHITECTURE.md): how the pieces fit
- [CONCEPTS.md](docs/CONCEPTS.md): the ideas in plain words, plus formulas
- [DATA_CONTRACT.md](docs/DATA_CONTRACT.md): exact data formats
- [ROADMAP.md](docs/ROADMAP.md): build order
- [CLAUDE.md](CLAUDE.md): rules for Claude Code
