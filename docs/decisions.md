# Decisions, trade-offs and operations

## Data handling
| Problem found | Decision |
|---|---|
| 10 people entered twice (same email, different case or spaces) | Keep the oldest record, fill its blanks from the copy, re-point child records |
| 9 leads with missing or invalid email | Quarantine; their child records are quarantined too |
| 6 repeated activity ids | Keep the first |
| Child records for unknown lead ids | Quarantine |
| 4 future-dated activities | Quarantine; a future event cannot have happened |
| Three date formats | Parse the three listed in the data dictionary; `DD/MM` is never read as `MM/DD` |
| Short phone numbers, blank company size | Keep the lead; phone is left empty, unknown size counts as small |

## Trade-offs
- **Standard library only.** Nothing to install, and SQLite is enough for this volume.
- **Full refresh, not incremental.** Simple and idempotent. Incremental loading would be next for large data.
- **Invalid records are rejected, invalid contact details are blanked.** Email is the identity key; phone is not.
- **One stage per lead.** A renewal with a serious ticket shows as At Risk. `days_to_renewal` is stored so it is still counted in the renewal value.

## Running it nightly
- Schedule with cron or a workflow tool after the CRM export lands: `python src/pipeline.py --today <run date>`.
- **Detecting a bad run:** the pipeline stops before loading if any file is empty or more than 10% of its rows are rejected. I would also alert on a non-zero exit code, and on large day-to-day changes in row counts or queue sizes (not built).
- **Rule changes:** thresholds are in `src/config.json`. For example, change `sql_score` from 60 to 70 and set `rule_version` to `v2`. `stage_snapshots` keeps each day's stage with the version used, so earlier days are not rewritten. Do not re-run past dates with new rules. Snapshots live in the database, so it must be persisted and backed up.

## With more time
Incremental loading, config validation, more tests for the quarantine rules, alerts, and tuning score weights against won and lost deals.
