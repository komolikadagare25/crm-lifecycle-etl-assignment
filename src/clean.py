"""Field cleaning, de-duplication and quarantine."""
import re
from datetime import datetime

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y")   # as listed in the data dictionary
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}")
COUNTRIES = {"usa": "United States", "us": "United States", "united states": "United States",
             "uk": "United Kingdom", "united kingdom": "United Kingdom",
             "in": "India", "india": "India", "germany": "Germany", "uae": "UAE"}
LEAD_STATUSES = {"new", "working", "qualified", "converted", "lost", "disqualified"}
ALLOWED = {
    "activities": ("activity_type", {"web_visit", "email_open", "form_submit", "call", "meeting", "demo_request"}),
    "opportunities": ("stage", {"Qualification", "Proposal", "Negotiation", "Closed Won", "Closed Lost"}),
    "tickets": ("status", {"Open", "Pending", "Escalated", "Closed"}),
}


def parse_date(text):
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            pass
    return None


def parse_amount(text):
    try:
        value = float(text.replace("$", "").replace(",", "").strip())
    except ValueError:
        return None
    return value if value > 0 else None


def clean_email(text):
    email = text.strip().lower()
    return email if EMAIL.fullmatch(email) else None


def clean_phone(text):
    """Keep a phone only if it has at least 10 digits; a bad phone does not reject the lead."""
    digits = re.sub(r"\D", "", text)
    if len(digits) < 10:
        return None
    return ("+" if text.strip().startswith("+") else "") + digits


def reject(rejects, source, record_id, reason, row):
    rejects.append({"source": source, "record_id": record_id, "reason": reason,
                    "raw_record": " | ".join(row.values())})


def clean_leads(rows, today, rejects):
    """Return (leads by id, {duplicate lead_id: surviving lead_id})."""
    valid = []
    for row in rows:
        email = clean_email(row["email"])
        created = parse_date(row["created_date"])
        status = row["lead_status"].strip().lower()
        if not email:
            reason = "missing email" if not row["email"].strip() else "invalid email"
        elif not created or created > today:
            reason = "invalid or future created_date"
        elif status not in LEAD_STATUSES:
            reason = "unknown lead_status"
        else:
            size = row["company_size"].strip()
            valid.append(({
                "lead_id": row["lead_id"].strip(),
                "first_name": row["first_name"].strip().title(),
                "last_name": row["last_name"].strip().title(),
                "email": email,
                "phone": clean_phone(row["phone"]),
                "company": row["company"].strip() or None,
                "company_size": int(size) if size.isdigit() else None,
                "industry": row["industry"].strip() or None,
                "country": COUNTRIES.get(row["country"].strip().lower(), "Unknown"),
                "source": row["source"].strip(),
                "lead_status": status.title(),
                "created_date": created,
                "owner": row["owner"].strip() or None,
            }, row))
            continue
        reject(rejects, "leads", row["lead_id"], reason, row)

    # Same email = same person. The oldest record survives; its blanks are filled from the copies.
    leads, id_map, by_email = {}, {}, {}
    for lead, row in sorted(valid, key=lambda v: (v[0]["created_date"], v[0]["lead_id"])):
        keeper = by_email.get(lead["email"])
        if keeper is None:
            by_email[lead["email"]] = leads[lead["lead_id"]] = lead
            continue
        for field, value in lead.items():
            if keeper[field] is None:
                keeper[field] = value
        id_map[lead["lead_id"]] = keeper["lead_id"]
        reject(rejects, "leads", lead["lead_id"], f"duplicate merged into {keeper['lead_id']}", row)
    return leads, id_map


def clean_children(source, rows, leads, id_map, today, rejects):
    """Validate activities, opportunities, orders or tickets and attach them to surviving leads."""
    key = {"activities": "activity_id", "opportunities": "opp_id",
           "orders": "order_id", "tickets": "ticket_id"}[source]
    date_fields = {"activities": ["activity_date"], "opportunities": ["close_date"],
                   "orders": ["order_date", "contract_end_date"], "tickets": ["opened_date"]}[source]
    clean, seen = [], set()
    for row in rows:
        record = {k: v.strip() for k, v in row.items()}
        record["lead_id"] = id_map.get(record["lead_id"], record["lead_id"])
        reason = None
        if record[key] in seen:
            reason = "repeated id"
        elif record["lead_id"] not in leads:
            reason = "lead_id not found or lead was rejected"
        for field in date_fields:
            record[field] = parse_date(record[field])
            if not record[field]:
                reason = reason or f"invalid {field}"
        if not reason and source in ("activities", "orders", "tickets") and record[date_fields[0]] > today:
            reason = f"{date_fields[0]} is in the future"
        if "amount" in record:
            record["amount"] = parse_amount(record["amount"])
            if record["amount"] is None:
                reason = reason or "invalid amount"
        if source in ALLOWED:
            field, allowed = ALLOWED[source]
            if record[field] not in allowed:
                reason = reason or f"unknown {field}"
        if reason:
            reject(rejects, source, row[key], reason, row)
        else:
            seen.add(record[key])
            clean.append(record)
    return clean
