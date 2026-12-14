# Data Model, Indexing & Partitioning (`docs/data-model.md`)

## 1. Why PostgreSQL 16 + `pgvector`
- **Cross-claim SQL & Integrity:** Daily meal caps (`SUM() OVER (PARTITION BY employee_id, bill_date)`) and duplicate-bill prevention (`UNIQUE` partial index on `(vendor, bill_number, bill_date, amount)`) are enforced natively in the database.
- **Unified Store:** Relational tables (`claims`, `bills`, `decisions`), raw extracted `JSONB` (`idx_bills_raw_gin`), full-text search (`tsvector` + GIN), and vector search (`pgvector` HNSW) reside in one ACID engine.

## 2. Core Tables (`backend/db/schema.sql`)
- `policy_versions` & `policy_rules`: Versioned numbered rules with `one_active_policy` partial unique index (`WHERE is_active`), `embedding vector(768)`, and generated `tsvector`.
- `claims` & `bills`: Claim metadata + extracted bill fields, `CHECK (amount >= 0)`, `CHECK (travel_end >= travel_start)`, `raw_extracted JSONB`, and `idx_bills_no_duplicate`.
- `decisions` & `audit_logs`: Written together in a single ACID transaction via `save_claim_and_decision()`.
- `claims_history`: 50,000-row table for index benchmarking.

## 3. Index Rationale (`backend/db/indexes.sql`)
1. `idx_hist_emp_date ON claims_history (employee_id, bill_date)`: Supports employee date-range lookups and daily meal-cap window queries.
2. `idx_hist_dup ON claims_history (vendor, bill_number, bill_date, amount)`: Supports historical duplicate-bill checks.
3. `idx_rules_hnsw` & `idx_rules_gin`: Hybrid semantic + keyword retrieval on active policy rules.
4. `idx_bills_raw_gin`: Fast querying over raw extracted JSONB payloads.

### Query-Plan Verification (`EXPLAIN ANALYZE`)
Run the following before and after applying `backend/db/indexes.sql` on the 50,000-row `claims_history` table:
```sql
EXPLAIN ANALYZE
SELECT employee_id, bill_date, SUM(amount)
FROM claims_history
WHERE employee_id = 'EMP007'
  AND bill_date BETWEEN '2026-01-01' AND '2026-01-31'
GROUP BY employee_id, bill_date;

EXPLAIN ANALYZE
SELECT id FROM claims_history
WHERE vendor = 'Spice Garden' AND bill_number = 'HIST-000100'
  AND bill_date = '2025-05-10' AND amount = 450.00;
```

## 4. Partitioning Design (50M-Row Scale — `backend/db/partition_demo.sql`)
- **Strategy:** Declarative `RANGE` partitioning on `claims_history_partitioned (bill_date)` by month.
- **Speeds up:** Date-bounded history scans and fiscal archival (`DROP`/`DETACH PARTITION`).
- **Trade-off:** Queries without a `bill_date` predicate scan all partitions.
