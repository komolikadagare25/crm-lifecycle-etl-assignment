-- Q1. Leads in each lifecycle stage
SELECT stage, COUNT(*) AS leads FROM lead_routing GROUP BY stage ORDER BY leads DESC;

-- Q2. Workload per team and priority
SELECT team, priority, COUNT(*) AS leads FROM lead_routing GROUP BY team, priority ORDER BY team, priority;

-- Q3. Lifetime value of customers whose contract ends in the next 90 days
-- (includes those currently routed to Service because of a serious ticket)
SELECT team, COUNT(*) AS customers, SUM(lifetime_value) AS lifetime_value
FROM lead_routing WHERE days_to_renewal BETWEEN 0 AND 90 GROUP BY team
UNION ALL
SELECT 'TOTAL', COUNT(*), SUM(lifetime_value) FROM lead_routing WHERE days_to_renewal BETWEEN 0 AND 90;

-- Q4. Share of SQL-or-better leads by source (SQL-or-better = SQL, Opportunity or customer)
SELECT l.source, COUNT(*) AS leads,
       SUM(r.is_customer = 1 OR r.stage IN ('SQL', 'Opportunity')) AS sql_or_better,
       ROUND(100.0 * SUM(r.is_customer = 1 OR r.stage IN ('SQL', 'Opportunity')) / COUNT(*), 1) AS pct
FROM lead_routing r JOIN leads l USING (lead_id) GROUP BY l.source ORDER BY pct DESC;

-- Q5. Customers with a high-severity unresolved ticket, ranked by value
SELECT r.lead_id, l.company, r.lifetime_value, COUNT(t.ticket_id) AS open_high_tickets
FROM lead_routing r JOIN leads l USING (lead_id) JOIN tickets t USING (lead_id)
WHERE r.is_customer = 1 AND t.severity = 'High' AND t.status <> 'Closed'
GROUP BY r.lead_id ORDER BY r.lifetime_value DESC;

-- ===== RESULTS (run date 2026-11-16) =====
-- ## Q1. Leads in each lifecycle stage
-- 
-- | stage | leads |
-- |---|---|
-- | Subscriber | 80 |
-- | SQL | 26 |
-- | Opportunity | 23 |
-- | MQL | 21 |
-- | Onboarding | 16 |
-- | Churned | 15 |
-- | Active Customer | 15 |
-- | Disqualified | 11 |
-- | Dormant | 10 |
-- | Renewal Due | 9 |
-- | Lost | 7 |
-- | At Risk | 7 |
-- 
-- ## Q2. Workload per team and priority
-- 
-- | team | priority | leads |
-- |---|---|---|
-- | Account Management | P3 | 15 |
-- | Customer Success | P2 | 16 |
-- | Enterprise Sales | P1 | 9 |
-- | Enterprise Sales | P2 | 6 |
-- | Enterprise Sales | P3 | 7 |
-- | Inside Sales | P1 | 20 |
-- | Inside Sales | P2 | 14 |
-- | Inside Sales | P3 | 14 |
-- | Marketing Nurture | P4 | 91 |
-- | Reactivation | P3 | 7 |
-- | Reactivation | P4 | 10 |
-- | Renewals | P1 | 5 |
-- | Renewals | P2 | 4 |
-- | Service | P1 | 7 |
-- | Win-back | P1 | 5 |
-- | Win-back | P2 | 10 |
-- 
-- ## Q3. Lifetime value of customers whose contract ends in the next 90 days
-- 
-- | team | customers | lifetime_value |
-- |---|---|---|
-- | Renewals | 9 | 298000.0 |
-- | Service | 3 | 125000.0 |
-- | TOTAL | 12 | 423000.0 |
-- 
-- ## Q4. Share of SQL-or-better leads by source (SQL-or-better = SQL, Opportunity or customer)
-- 
-- | source | leads | sql_or_better | pct |
-- |---|---|---|---|
-- | Paid Search | 34 | 19 | 55.9 |
-- | Trade Show | 30 | 16 | 53.3 |
-- | Referral | 34 | 17 | 50.0 |
-- | Website | 40 | 19 | 47.5 |
-- | Webinar | 34 | 15 | 44.1 |
-- | Outbound | 32 | 12 | 37.5 |
-- | Partner | 36 | 13 | 36.1 |
-- 
-- ## Q5. Customers with a high-severity unresolved ticket, ranked by value
-- 
-- | lead_id | company | lifetime_value | open_high_tickets |
-- |---|---|---|---|
-- | L0118 | Pioneer Finance 91 | 120000.0 | 1 |
-- | L0175 | Summit Labs 79 | 60000.0 | 1 |
-- | L0139 | Apex Foods 36 | 60000.0 | 1 |
-- | L0228 | Apex Health 48 | 24000.0 | 1 |
-- | L0133 | Cedar Studio 72 | 12000.0 | 1 |
-- | L0123 | North Finance 65 | 5000.0 | 1 |
-- | L0037 | Pioneer Logistics 58 | 5000.0 | 1 |
