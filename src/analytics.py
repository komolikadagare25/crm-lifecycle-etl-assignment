"""Run sql/analytics.sql against the warehouse and save the results."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
con = sqlite3.connect(ROOT / "output" / "warehouse.db")
report = []
for block in (ROOT / "sql" / "analytics.sql").read_text().split(";"):
    if "SELECT" not in block:
        continue
    cursor = con.execute(block)
    title = next(l for l in block.strip().splitlines() if l.startswith("-- Q"))[3:]
    header = [c[0] for c in cursor.description]
    report += [f"## {title}", "", "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    report += ["| " + " | ".join(str(v) for v in row) + " |" for row in cursor]
    report.append("")
print("\n".join(report))
