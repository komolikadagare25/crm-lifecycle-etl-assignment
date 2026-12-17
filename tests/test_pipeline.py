import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import json
from clean import clean_email, clean_leads, clean_phone, parse_amount, parse_date
from pipeline import ROOT, run
from rules import classify

TODAY = date(2026, 11, 16)
CFG = json.loads((ROOT / "src" / "config.json").read_text())


def days(n):
    return TODAY + timedelta(days=n)


def route(status="New", size=50, acts=(), opps=(), orders=(), tickets=()):
    lead = {"lead_status": status, "company_size": size, "created_date": days(-10)}
    return classify(lead, list(acts), list(opps), list(orders), list(tickets), TODAY, CFG)


def order(bought, ends):
    return {"order_date": days(bought), "contract_end_date": days(ends), "amount": 100}


class Cleaning(unittest.TestCase):
    def test_three_date_formats(self):
        for text in ("2026-10-30", "30/10/2026", "30-Oct-2026"):
            self.assertEqual(parse_date(text), date(2026, 10, 30))
        self.assertIsNone(parse_date("31/02/2026"))

    def test_fields(self):
        self.assertEqual(parse_amount("$120,000"), 120000)
        self.assertEqual(clean_email("  A.B@Example.COM "), "a.b@example.com")
        self.assertIsNone(clean_email("john@@mail.com"))
        self.assertIsNone(clean_phone("12345"))

    def test_duplicates_merge_into_oldest(self):
        base = dict(first_name="a", last_name="b", phone="", company="", company_size="", industry="",
                    country="IN", source="Website", lead_status="new", owner="")
        rows = [dict(base, lead_id="L2", email="X@y.com", created_date="2026-02-01", owner="s.ali"),
                dict(base, lead_id="L1", email="x@y.com", created_date="2026-01-01")]
        leads, id_map = clean_leads(rows, TODAY, [])
        self.assertEqual(id_map, {"L2": "L1"})
        self.assertEqual(leads["L1"]["owner"], "s.ali")


class Routing(unittest.TestCase):
    def test_serious_ticket_beats_renewal(self):
        ticket = {"ticket_id": "T1", "status": "Open", "severity": "High", "opened_date": days(-1)}
        self.assertEqual(route(orders=[order(-300, 20)], tickets=[ticket])[1], "Service")

    def test_customer_stages(self):
        self.assertEqual(route(orders=[order(-400, -5)])[1], "Win-back")
        self.assertEqual(route(orders=[order(-300, 90)])[1], "Renewals")
        self.assertEqual(route(orders=[order(-10, 355)])[1], "Customer Success")
        self.assertEqual(route(orders=[order(-120, 245)])[1], "Account Management")

    def test_open_opportunity_by_size(self):
        opp = {"stage": "Proposal", "amount": 8000}
        self.assertEqual(route(size=50, opps=[opp])[1], "Inside Sales")
        self.assertEqual(route(size=3000, opps=[opp])[1], "Enterprise Sales")

    def test_recent_demo_is_sql(self):
        demo = {"activity_type": "demo_request", "activity_date": days(-2)}
        self.assertEqual(route(acts=[demo])[0], "SQL")

    def test_disqualified_is_suppressed(self):
        self.assertEqual(route(status="Disqualified")[0], "Disqualified")


class Idempotency(unittest.TestCase):
    def test_second_run_adds_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)

            def counts():
                con = sqlite3.connect(out / "warehouse.db")
                names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
                result = {n: con.execute(f"SELECT COUNT(*) FROM {n}").fetchone()[0] for n in names}
                con.close()
                return result

            run(TODAY, out=out)
            first = counts()
            run(TODAY, out=out)
            self.assertEqual(first, counts())


if __name__ == "__main__":
    unittest.main()
