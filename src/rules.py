"""Lead score, lifecycle stage and team routing. All thresholds live in config.json."""
OPEN_STAGES = {"Qualification", "Proposal", "Negotiation"}
TEAMS = ["Inside Sales", "Enterprise Sales", "Customer Success", "Service", "Renewals",
         "Win-back", "Account Management", "Marketing Nurture", "Reactivation"]


def lead_score(activities, today, cfg):
    """Points per activity; full weight up to 30 days old, half up to 90, then nothing. Max 100."""
    by_type = {}
    for a in activities:
        age = (today - a["activity_date"]).days
        if age < 0 or age > cfg["active_days"]:
            continue
        factor = 1 if age <= cfg["recent_days"] else 0.5
        kind = a["activity_type"]
        by_type[kind] = by_type.get(kind, 0) + cfg["weights"][kind] * factor
    total = sum(min(points, cfg["type_caps"].get(kind, 100)) for kind, points in by_type.items())
    return min(100, round(total))


def classify(lead, activities, opps, orders, tickets, today, cfg):
    """Return (stage, team, priority, reason). The first matching rule wins."""
    score = lead_score(activities, today, cfg)
    big = (lead["company_size"] or 0) >= cfg["enterprise_company_size"]

    # 1. A serious unresolved ticket beats everything, so no sales contact goes out.
    serious = [t for t in tickets if t["status"] != "Closed"
               and (t["severity"] == "High" or t["status"] == "Escalated")]
    if serious:
        t = sorted(serious, key=lambda x: (x["status"] != "Escalated", x["opened_date"]))[0]
        return "At Risk", "Service", "P1", f"{t['severity']} severity ticket {t['ticket_id']} is {t['status']}"

    # 2. Customers (at least one order)
    if orders:
        days_left = (max(o["contract_end_date"] for o in orders) - today).days
        age = (today - min(o["order_date"] for o in orders)).days
        if days_left < 0:
            return ("Churned", "Win-back", "P1" if -days_left <= 90 else "P2",
                    f"Contract lapsed {-days_left} days ago")
        if days_left <= cfg["renewal_window_days"]:
            return ("Renewal Due", "Renewals", "P1" if days_left <= 30 else "P2",
                    f"Contract ends in {days_left} days")
        if age <= cfg["onboarding_days"]:
            return "Onboarding", "Customer Success", "P2", f"First order {age} days ago"
        return "Active Customer", "Account Management", "P3", f"Contract ends in {days_left} days"

    # 3. Prospects
    if lead["lead_status"] == "Disqualified":
        return "Disqualified", "Marketing Nurture", "P4", "Disqualified by sales: suppress from outreach"

    open_opps = [o for o in opps if o["stage"] in OPEN_STAGES]
    if open_opps:
        value = sum(o["amount"] for o in open_opps)
        team = "Enterprise Sales" if big or value >= cfg["enterprise_amount"] else "Inside Sales"
        priority = "P1" if any(o["stage"] == "Negotiation" for o in open_opps) else "P2"
        return "Opportunity", team, priority, f"Open opportunity worth ${value:,.0f}"

    if lead["lead_status"] == "Lost" or any(o["stage"] == "Closed Lost" for o in opps):
        return "Lost", "Reactivation", "P3", "Lead marked Lost or opportunity Closed Lost"

    sales = "Enterprise Sales" if big else "Inside Sales"
    demo = any(a["activity_type"] == "demo_request"
               and 0 <= (today - a["activity_date"]).days <= cfg["recent_days"] for a in activities)
    if demo:
        return "SQL", sales, "P1", f"Demo requested in the last {cfg['recent_days']} days (score {score})"
    if score >= cfg["sql_score"]:
        return "SQL", sales, "P1", f"Score {score} is at least {cfg['sql_score']}"
    if lead["lead_status"] == "Qualified":
        return "SQL", sales, "P2", f"Marked Qualified by sales (score {score})"

    last_seen = max([a["activity_date"] for a in activities] + [lead["created_date"]])
    idle = (today - last_seen).days
    if idle > cfg["active_days"]:
        return "Dormant", "Reactivation", "P4", f"No activity for {idle} days"
    if score >= cfg["mql_score"]:
        return "MQL", sales, "P3", f"Score {score} is at least {cfg['mql_score']}"
    return "Subscriber", "Marketing Nurture", "P4", f"Low engagement (score {score})"
