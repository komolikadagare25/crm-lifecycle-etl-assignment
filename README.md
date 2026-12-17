# CRM Lifecycle ETL

Cleans five CRM extracts, assigns every lead a lifecycle stage, team and priority, and writes one work queue per team.

## Run
Needs Python 3.9 or newer. No packages to install. From the project folder:

```bash
python src/pipeline.py --today 2026-11-16
python src/analytics.py
python -m unittest discover -s tests
```

## Layout
| Path | Contents |
|---|---|
| `src/clean.py` | Cleaning, de-duplication, quarantine |
| `src/rules.py` | Lead score and routing rules |
| `src/pipeline.py` | Extract, quality gate, load, export, logging |
| `src/config.json` | Weights and thresholds |
| `output/queues/` | One file per team |
| `output/rejects.csv` | Every record not loaded, with the reason |
| `sql/` | Questions and results |
| `docs/` | Lifecycle design and decisions |

The warehouse is written to `output/warehouse.db` (not committed).
