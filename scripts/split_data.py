"""Seeded train/dev vs. sealed test splitter for Track A.

Seals >=30 test claims before any tuning and writes a committed manifest
(`data/sample/sealed_split_manifest.json`) recording the seed and sealed IDs.
"""

from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

SPLIT_SEED = 20261214
GENERATED_DIR = Path("data/generated")
MANIFEST_PATH = Path("data/sample/sealed_split_manifest.json")
SAMPLE_PATH = Path("data/sample/sample_claims.jsonl")
SAMPLE_SIZE = 5


def split_claims(
    claims: list[dict],
    test_count: int = 35,
    seed: int = SPLIT_SEED,
) -> tuple[list[dict], list[dict]]:
    """Stratified split by case_type into dev and sealed test sets."""
    if len(claims) < test_count + 10:
        raise ValueError("Not enough claims to create sealed test split.")

    rng = random.Random(seed)
    by_type: dict[str, list[dict]] = defaultdict(list)
    for row in claims:
        by_type[row["case_type"]].append(row)

    sealed: list[dict] = []
    dev: list[dict] = []

    ratio = test_count / len(claims)
    for case_type in sorted(by_type):
        group = list(by_type[case_type])
        rng.shuffle(group)
        n_test = max(1, round(len(group) * ratio))
        sealed.extend(group[:n_test])
        dev.extend(group[n_test:])

    # Adjust exact sealed count if rounding drifted
    while len(sealed) > test_count:
        dev.append(sealed.pop())
    while len(sealed) < test_count and dev:
        sealed.append(dev.pop())

    return dev, sealed


def main() -> None:
    claims_path = GENERATED_DIR / "claims.jsonl"
    if not claims_path.exists():
        raise FileNotFoundError(f"Missing {claims_path}. Run `python -m scripts.generate_data` first.")

    with claims_path.open("r", encoding="utf-8") as f:
        claims = [json.loads(line) for line in f if line.strip()]

    dev, sealed = split_claims(claims, test_count=35, seed=SPLIT_SEED)

    dev_path = GENERATED_DIR / "dev_claims.jsonl"
    sealed_path = GENERATED_DIR / "sealed_test_claims.jsonl"
    with dev_path.open("w", encoding="utf-8") as f:
        for row in dev:
            f.write(json.dumps(row) + "\n")
    with sealed_path.open("w", encoding="utf-8") as f:
        for row in sealed:
            f.write(json.dumps(row) + "\n")

    # Preview sample comes from dev claims only, so no sealed claim/label is ever committed as a sample.
    SAMPLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SAMPLE_PATH.open("w", encoding="utf-8") as f:
        for row in sorted(dev, key=lambda r: r["claim_id"])[:SAMPLE_SIZE]:
            f.write(json.dumps(row) + "\n")

    manifest = {
        "seed": SPLIT_SEED,
        "total_claims": len(claims),
        "dev_count": len(dev),
        "sealed_test_count": len(sealed),
        "sealed_claim_ids": sorted(r["claim_id"] for r in sealed),
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Split complete: {len(dev)} dev, {len(sealed)} sealed test -> {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
