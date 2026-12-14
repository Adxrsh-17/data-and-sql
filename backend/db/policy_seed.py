"""Self-contained policy parser used by `scripts/load_db.py`.

Parses `data/policy.md` headings of the form `## R01 [meal]: Title` into
`PolicyRule` objects. P1 owns this so the DB loader has no dependency on P2's
ingestion package; P2's embedder fills `policy_rules.embedding` afterwards.
"""

from __future__ import annotations

import hashlib
import re

from backend.contracts import PolicyRule

RULE_HEADING = re.compile(r"^##\s+(R\d{2,3})\s+\[([\w-]+)\]:\s*(.+?)\s*$")


def compute_policy_sha256(policy_text: str) -> str:
    """Stable content hash used as the policy version identity."""
    return hashlib.sha256(policy_text.encode("utf-8")).hexdigest()


def parse_policy_markdown(policy_text: str) -> list[PolicyRule]:
    """Return numbered rules in document order; raise if none or duplicates are found."""
    rules: list[PolicyRule] = []
    current: dict | None = None
    body: list[str] = []

    def flush() -> None:
        if current is None:
            return
        rules.append(
            PolicyRule(
                rule_id=current["rule_id"],
                category=current["category"],
                title=current["title"],
                rule_text=" ".join(line.strip() for line in body if line.strip()),
            )
        )

    for line in policy_text.splitlines():
        match = RULE_HEADING.match(line)
        if match:
            flush()
            current = {"rule_id": match[1], "category": match[2], "title": match[3]}
            body = []
        elif current is not None:
            body.append(line)
    flush()

    if not rules:
        raise ValueError("No numbered rules found (expected '## R01 [category]: Title').")
    ids = [r.rule_id for r in rules]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate rule ids in policy.")
    return rules
