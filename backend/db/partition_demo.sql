-- Stretch: Declarative Range Partitioning Design for 50M+ Claims History
-- Range-partitioning by bill_date (monthly) enables partition pruning on date-bounded
-- lookups and cheap archival (DROP/DETACH PARTITION) for older fiscal quarters.

CREATE TABLE IF NOT EXISTS claims_history_partitioned (
    id          BIGSERIAL,
    employee_id TEXT NOT NULL,
    bill_date   DATE NOT NULL,
    vendor      TEXT NOT NULL,
    bill_number TEXT NOT NULL,
    amount      NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    category    TEXT NOT NULL,
    PRIMARY KEY (bill_date, id)
) PARTITION BY RANGE (bill_date);

CREATE TABLE IF NOT EXISTS claims_history_2026_10 PARTITION OF claims_history_partitioned
    FOR VALUES FROM ('2026-10-01') TO ('2026-11-01');

CREATE TABLE IF NOT EXISTS claims_history_2026_11 PARTITION OF claims_history_partitioned
    FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');

CREATE TABLE IF NOT EXISTS claims_history_2026_12 PARTITION OF claims_history_partitioned
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

CREATE TABLE IF NOT EXISTS claims_history_default PARTITION OF claims_history_partitioned DEFAULT;

CREATE INDEX IF NOT EXISTS idx_hist_part_emp_date
    ON claims_history_partitioned (employee_id, bill_date);
