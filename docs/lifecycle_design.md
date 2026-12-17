# Lifecycle design

Rules are checked **top to bottom and the first match wins**, so every clean lead gets exactly one stage and team.

| # | Stage | Entry condition | Team | Priority | Why this team |
|---|---|---|---|---|---|
| 1 | At Risk | Unresolved ticket that is High severity or Escalated | Service | P1 | Fix the problem before anyone sells |
| 2 | Churned | Customer, latest contract end is past | Win-back | P1 if lapsed 90 days or less, else P2 | Recent lapses are easier to recover |
| 3 | Renewal Due | Customer, contract ends in 0-90 days | Renewals | P1 if 30 days or less, else P2 | Revenue at stake with a deadline |
| 4 | Onboarding | Customer, first order 90 days old or less | Customer Success | P2 | Early adoption drives renewal |
| 5 | Active Customer | Any other customer | Account Management | P3 | Retention and upsell |
| 6 | Disqualified | Status Disqualified | Marketing Nurture | P4 | Parked; suppress from outreach |
| 7 | Opportunity | Open opportunity | Sales | P1 in Negotiation, else P2 | A deal is in progress |
| 8 | Lost | Status Lost, or a Closed Lost opportunity | Reactivation | P3 | Needs a different approach later |
| 9 | SQL | Demo request in 30 days, or score 60+, or status Qualified | Sales | P1 (P2 if only marked Qualified) | Ready for a call |
| 10 | Dormant | No activity (or creation) for more than 90 days | Reactivation | P4 | Gone quiet |
| 11 | MQL | Score 30-59 | Sales | P3 | Interested, needs qualifying |
| 12 | Subscriber | Everything else | Marketing Nurture | P4 | Not ready for sales |

**Customer** means at least one order. **Sales** means Enterprise Sales if the company has 500+ employees (or, for opportunities, open value of $50,000+), otherwise Inside Sales.

## Lead score (0-100)
Demo request 30, meeting 20, call 10, form submit 10, web visit 3, email open 1. Full points for the last 30 days, half for 31-90 days, none after that. Web visits are capped at 15 and email opens at 5, so passive activity alone cannot make a lead sales-ready.

## Assumed business rules and questions to confirm
1. A serious ticket pauses all sales and renewal outreach. *Should Renewals still work an at-risk account that is close to expiry, alongside Service?*
2. The renewal window is 90 days. *How long does a renewal take, and is it longer for large accounts?*
3. 500 employees or $50,000 marks an enterprise deal. *Where is the real boundary between the two sales teams?*
4. A score of 60 or a recent demo request means SQL. *Which actions have historically led to won deals?*
5. Disqualified leads should not be contacted. *Can they ever come back?*
