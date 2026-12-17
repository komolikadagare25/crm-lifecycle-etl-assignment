"""Nightly ETL: extract -> clean -> classify -> load.  Run: python src/pipeline.py --today 2026-11-16"""
import argparse
import csv
import json
import logging
import sqlite3
from collections import defaultdict
from datetime import date
from pathlib import Path

from clean import clean_children, clean_leads
from rules import TEAMS, classify, lead_score

ROOT = Path(__file__).resolve().parent.parent
CHILDREN = ["activities", "opportunities", "orders", "tickets"]
log = logging.getLogger("crm_etl")


def extract(folder):
    data = {}
    for name in ["leads"] + CHILDREN:
        with open(folder / f"{name}.csv", newline="", encoding="utf-8-sig") as f:
            data[name] = list(csv.DictReader(f))
        log.info("extract %-13s rows=%d", name, len(data[name]))
    return data


def transform(raw, today, cfg):
    rejects = []
    leads, id_map = clean_leads(raw["leads"], today, rejects)
    tables = {n: clean_children(n, raw[n], leads, id_map, today, rejects) for n in CHILDREN}

    grouped = {n: defaultdict(list) for n in CHILDREN}
    for name, rows in tables.items():
        for row in rows:
            grouped[name][row["lead_id"]].append(row)

    routing = []
    for lead_id, lead in leads.items():
        acts, opps, orders, tickets = (grouped[n][lead_id] for n in CHILDREN)
        stage, team, priority, reason = classify(lead, acts, opps, orders, tickets, today, cfg)
        end = max((o["contract_end_date"] for o in orders), default=None)
        routing.append({
            "lead_id": lead_id, "stage": stage, "team": team, "priority": priority, "reason": reason,
            "score": lead_score(acts, today, cfg), "is_customer": int(bool(orders)),
            "lifetime_value": sum(o["amount"] for o in orders),
            "days_to_renewal": (end - today).days if end else None,
        })
    tables["leads"] = list(leads.values())
    tables["lead_routing"] = routing

    for name, rows in tables.items():
        log.info("clean   %-13s rows=%d", name, len(rows))
    for name in raw:
        log.info("reject  %-13s rows=%d", name, sum(r["source"] == name for r in rejects))
    return tables, rejects


def quality_gate(raw, rejects, cfg):
    """Stop before loading if the extract looks broken, so yesterday's data stays in place."""
    for name, rows in raw.items():
        bad = sum(r["source"] == name for r in rejects)
        if not rows or bad / len(rows) > cfg["max_reject_rate"]:
            raise SystemExit(f"Bad run: {name} has {len(rows)} rows and {bad} rejects. Nothing loaded.")


def load(db_path, tables, rejects, today, cfg):
    """Full refresh in one transaction, so re-running never duplicates rows."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    keys = {"leads": "lead_id", "lead_routing": "lead_id", "activities": "activity_id",
            "opportunities": "opp_id", "orders": "order_id", "tickets": "ticket_id"}
    with con:
        for name, rows in list(tables.items()) + [("rejects", rejects)]:
            if not rows:
                continue
            cols = list(rows[0])
            defs = ", ".join(c + (" PRIMARY KEY" if c == keys.get(name) else "") for c in cols)
            con.execute(f"CREATE TABLE IF NOT EXISTS {name} ({defs})")
            con.execute(f"DELETE FROM {name}")
            con.executemany(
                f"INSERT INTO {name} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                [[v.isoformat() if isinstance(v, date) else v for v in r.values()] for r in rows])
        # History: one row per lead per run date, stamped with the rule version used.
        con.execute("""CREATE TABLE IF NOT EXISTS stage_snapshots (run_date, lead_id, stage, team,
                       priority, score, rule_version, PRIMARY KEY (run_date, lead_id))""")
        con.execute("DELETE FROM stage_snapshots WHERE run_date = ?", (today.isoformat(),))
        con.executemany("INSERT INTO stage_snapshots VALUES (?,?,?,?,?,?,?)",
                        [(today.isoformat(), r["lead_id"], r["stage"], r["team"], r["priority"],
                          r["score"], cfg["rule_version"]) for r in tables["lead_routing"]])
    con.close()
    log.info("load    %s", db_path)


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def export(out, tables, rejects):
    leads = {l["lead_id"]: l for l in tables["leads"]}
    fields = ["lead_id", "first_name", "last_name", "email", "phone", "company", "owner",
              "stage", "priority", "score", "lifetime_value", "reason"]
    for team in TEAMS:
        rows = [{k: {**leads[r["lead_id"]], **r}[k] for k in fields}
                for r in tables["lead_routing"] if r["team"] == team]
        rows.sort(key=lambda r: (r["priority"], -r["lifetime_value"], -r["score"]))
        write_csv(out / "queues" / (team.lower().replace(" ", "_") + ".csv"), rows, fields)
        log.info("queue   %-18s rows=%d", team, len(rows))
    write_csv(out / "rejects.csv", rejects, ["source", "record_id", "reason", "raw_record"])


def run(today, data=ROOT / "data" / "raw", out=ROOT / "output"):
    cfg = json.loads((ROOT / "src" / "config.json").read_text())
    raw = extract(data)
    tables, rejects = transform(raw, today, cfg)
    quality_gate(raw, rejects, cfg)
    load(out / "warehouse.db", tables, rejects, today, cfg)
    export(out, tables, rejects)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--today", required=True, type=date.fromisoformat, help="YYYY-MM-DD")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(parser.parse_args().today)
