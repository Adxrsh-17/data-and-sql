"""Parameterized PostgreSQL queries for Track A: cross-claim SQL, duplicates, and ACID audit saves."""

from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal
from typing import Any

from backend.contracts import ClaimDecision, ClaimForm, ExtractedBill, PolicyRule, SQLFlags


def get_connection(database_url: str | None = None) -> Any:
    """Open a psycopg3 connection using DATABASE_URL."""
    import psycopg

    url = database_url or os.getenv("DATABASE_URL", "")
    if not url:
        raise ValueError("DATABASE_URL is not configured.")
    return psycopg.connect(url)


def activate_policy_version(conn: Any, policy_sha256: str, rules: list[PolicyRule]) -> int:
    """Insert and atomically activate a new policy version in a single transaction."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("SELECT id, version FROM policy_versions WHERE sha256 = %s;", (policy_sha256,))
            existing = cur.fetchone()
            if existing:
                version_id, _ = existing
                cur.execute("UPDATE policy_versions SET is_active = false WHERE is_active = true AND id <> %s;", (version_id,))
                cur.execute("UPDATE policy_rules SET is_active = false WHERE version_id <> %s;", (version_id,))
                cur.execute("UPDATE policy_versions SET is_active = true WHERE id = %s;", (version_id,))
                cur.execute("UPDATE policy_rules SET is_active = true WHERE version_id = %s;", (version_id,))
                return int(version_id)

            cur.execute("SELECT COALESCE(MAX(version), 0) + 1 FROM policy_versions;")
            next_version = int(cur.fetchone()[0])

            cur.execute("UPDATE policy_versions SET is_active = false WHERE is_active = true;")
            cur.execute("UPDATE policy_rules SET is_active = false WHERE is_active = true;")

            cur.execute(
                """
                INSERT INTO policy_versions (version, sha256, is_active)
                VALUES (%s, %s, true)
                RETURNING id;
                """,
                (next_version, policy_sha256),
            )
            version_id = int(cur.fetchone()[0])

            for rule in rules:
                cur.execute(
                    """
                    INSERT INTO policy_rules (version_id, rule_id, category, title, rule_text, is_active)
                    VALUES (%s, %s, %s, %s, %s, true);
                    """,
                    (version_id, rule.rule_id, rule.category, rule.title, rule.rule_text),
                )
    return version_id


def compute_sql_flags(
    conn: Any,
    claim: ClaimForm,
    bill: ExtractedBill,
    daily_meal_limit: Decimal = Decimal("800.00"),
) -> SQLFlags:
    """Compute duplicate-bill and cross-claim daily meal cap flags in PostgreSQL."""
    is_duplicate = False
    duplicate_bill_id: int | None = None
    daily_meal_total = Decimal("0.00")

    with conn.cursor() as cur:
        # 1. Duplicate check by file hash or composite (vendor, bill_number, bill_date, amount)
        cur.execute(
            """
            SELECT id
            FROM bills
            WHERE bill_sha256 = %s
               OR (
                   vendor = %s AND bill_number = %s
                   AND bill_date = %s AND amount = %s
               )
            LIMIT 1;
            """,
            (bill.bill_sha256, bill.vendor, bill.bill_number, bill.bill_date, bill.amount),
        )
        dup_row = cur.fetchone()
        if dup_row:
            is_duplicate = True
            duplicate_bill_id = int(dup_row[0])

        # 2. Cross-claim daily meal total via SQL window function
        target_date: date | None = bill.bill_date
        if bill.category == "meal" and target_date is not None:
            cur.execute(
                """
                WITH emp_meals AS (
                    SELECT
                        c.employee_id,
                        b.bill_date,
                        b.amount,
                        SUM(b.amount) OVER (PARTITION BY c.employee_id, b.bill_date) AS day_total
                    FROM bills b
                    JOIN claims c ON c.id = b.claim_id
                    WHERE b.category = 'meal'
                      AND c.employee_id = %s
                      AND b.bill_date = %s
                )
                SELECT COALESCE(MAX(day_total), 0)
                FROM emp_meals;
                """,
                (claim.employee_id, target_date),
            )
            row = cur.fetchone()
            if row and row[0] is not None:
                daily_meal_total = Decimal(str(row[0]))

    projected = daily_meal_total + (bill.amount or Decimal("0.00"))
    meal_cap_exceeded = bill.category == "meal" and projected > daily_meal_limit
    prior_approval_present = bool(
        claim.manager_note and "approved" in claim.manager_note.lower()
    )

    return SQLFlags(
        is_duplicate=is_duplicate,
        duplicate_bill_id=duplicate_bill_id,
        daily_meal_total=daily_meal_total,
        daily_meal_limit=daily_meal_limit,
        meal_cap_exceeded=meal_cap_exceeded,
        prior_approval_present=prior_approval_present,
    )


def save_claim_and_decision(
    conn: Any,
    claim: ClaimForm,
    bill: ExtractedBill,
    decision: ClaimDecision,
    raw_llm_output: dict[str, Any] | None = None,
) -> tuple[int, int]:
    """Persist claim, bill (if non-duplicate), decision, and audit log in one ACID transaction."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO claims (external_id, employee_id, grade, trip_purpose, travel_start, travel_end, manager_note)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (external_id) DO UPDATE SET manager_note = EXCLUDED.manager_note
                RETURNING id;
                """,
                (
                    str(claim.claim_id) if claim.claim_id is not None else None,
                    claim.employee_id,
                    claim.grade,
                    claim.trip_purpose,
                    claim.travel_start,
                    claim.travel_end,
                    claim.manager_note,
                ),
            )
            claim_db_id = int(cur.fetchone()[0])

            if not decision.sql_flags.is_duplicate:
                cur.execute(
                    """
                    INSERT INTO bills (claim_id, vendor, bill_number, bill_date, amount, category, gst_number, bill_sha256, raw_extracted)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT DO NOTHING;
                    """,
                    (
                        claim_db_id,
                        bill.vendor,
                        bill.bill_number,
                        bill.bill_date,
                        bill.amount,
                        bill.category,
                        bill.gst_number,
                        bill.bill_sha256,
                        json.dumps(bill.raw_extracted),
                    ),
                )

            cur.execute(
                """
                INSERT INTO decisions (claim_id, decision, rule_id, reason, model_version)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (
                    claim_db_id,
                    decision.decision,
                    decision.rule_id,
                    decision.reason,
                    decision.model_version,
                ),
            )
            decision_id = int(cur.fetchone()[0])

            cur.execute(
                """
                INSERT INTO audit_logs (decision_id, sql_flags, retrieved_rules, raw_llm_output, latency_ms)
                VALUES (%s, %s::jsonb, %s, %s::jsonb, %s);
                """,
                (
                    decision_id,
                    decision.sql_flags.model_dump_json(),
                    decision.retrieved_rules,
                    json.dumps(raw_llm_output or {}),
                    decision.latency_ms,
                ),
            )
    return claim_db_id, decision_id
