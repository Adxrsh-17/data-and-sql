-- Indexes backed by real query patterns (run EXPLAIN ANALYZE before & after on 50k claims_history)

-- Policy rule retrieval indexes
CREATE INDEX IF NOT EXISTS idx_rules_hnsw
    ON policy_rules USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_rules_gin
    ON policy_rules USING gin (tsv);

-- Raw extracted bill JSONB index
CREATE INDEX IF NOT EXISTS idx_bills_raw_gin
    ON bills USING gin (raw_extracted);

-- Claims history (50,000 rows) indexes for employee date-range & duplicate lookups
CREATE INDEX IF NOT EXISTS idx_hist_emp_date
    ON claims_history (employee_id, bill_date);

CREATE INDEX IF NOT EXISTS idx_hist_dup
    ON claims_history (vendor, bill_number, bill_date, amount);
