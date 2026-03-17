#!/usr/bin/env python3
"""
Stage 5: Assembly & Split
Deduplicates NL intents, assigns unique record IDs,
and produces stratified train/val/test JSONL splits.
"""

import json
import os
import random
import sys
from pathlib import Path
from collections import defaultdict
from datetime import datetime

from rich.console import Console

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.utils.deduplication import deduplicate_nl

console = Console()

VAL_FILE   = Path("validated/validated.jsonl")
SEED_FILE  = Path("seeds/gold_seeds.jsonl")
DATASET_DIR = Path("dataset")
DATASET_DIR.mkdir(exist_ok=True)
(DATASET_DIR / "seeds").mkdir(exist_ok=True)


def load_jsonl(path: Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(records: list[dict], path: Path):
    with open(path, "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


def stratified_split(records, seed_ids: set, train=0.80, val=0.10, test=0.10):
    """Seeds always go to test. Remainder split stratified by domain × complexity."""
    seeds_out   = [r for r in records if r["record_id"] in seed_ids]
    remainder   = [r for r in records if r["record_id"] not in seed_ids]

    # Group by (domain[:2], complexity)
    groups = defaultdict(list)
    for r in remainder:
        key = (r["metadata"]["domain"][:2], r["metadata"]["complexity_level"])
        groups[key].append(r)

    train_set, val_set, test_set = [], [], list(seeds_out)
    rng = random.Random(42)

    for recs in groups.values():
        rng.shuffle(recs)
        n = len(recs)
        n_train = int(n * train)
        n_val   = int(n * val)
        train_set += recs[:n_train]
        val_set   += recs[n_train:n_train + n_val]
        test_set  += recs[n_train + n_val:]

    return train_set, val_set, test_set


def main():
    console.print("\n[bold cyan]═══ Stage 5: Assembly & Split ═══[/bold cyan]\n")

    # Load validated records
    records = load_jsonl(VAL_FILE)
    console.print(f"  Loaded {len(records)} validated records")

    # Filter out failed generations (some seeds might have failed)
    records = [
        r for r in records 
        if r.get("nl_intent") != "FAILED_GENERATION" and r.get("tmf921_intent")
    ]
    console.print(f"  Valid records for assembly: {len(records)}")

    # Load seeds to identify seed IDs
    seeds = load_jsonl(SEED_FILE) if SEED_FILE.exists() else []
    seed_ids = {s["record_id"] for s in seeds}
    console.print(f"  Seed IDs: {len(seed_ids)}")

    # ── Deduplication ────────────────────────────────────────────────────────
    console.print("\n[bold]Deduplication (cosine similarity ≥ 0.92)[/bold]")
    pre_dedup = len(records)
    records = deduplicate_nl(records, threshold=0.92)
    post_dedup = len(records)
    removed = pre_dedup - post_dedup
    retention = post_dedup / pre_dedup * 100 if pre_dedup > 0 else 0
    console.print(f"  Before: {pre_dedup} → After: {post_dedup}")
    console.print(f"  Removed: {removed} ({100-retention:.1f}%)")
    console.print(f"  Retention: {retention:.1f}%")

    # ── Assign record IDs ────────────────────────────────────────────────────
    console.print("\n[bold]Assigning record IDs[/bold]")
    for i, r in enumerate(records):
        if "record_id" not in r or not r["record_id"].startswith("SEED-"):
            r["record_id"] = f"NL2TMF-{i+1:05d}"
        # Add expectation analysis to metadata
        ev = r["tmf921_intent"]["expression"]["expressionValue"]
        ICM = "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#"
        exp_types = set()
        param_count = 0
        for node in ev:
            for t in node.get("@type", []):
                short = t.split("#")[-1]
                if short.endswith("Expectation"):
                    exp_types.add(short)
                if short.endswith("Param"):
                    param_count += 1
        r["metadata"]["expectation_count"] = len(exp_types)
        r["metadata"]["param_count"] = param_count
        r["metadata"]["has_reporting_expectation"] = "ReportingExpectation" in exp_types
        r["metadata"]["is_seed"] = r["record_id"] in seed_ids
        r["metadata"]["created_at"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

    # ── Stratified Split ─────────────────────────────────────────────────────
    console.print("\n[bold]Stratified Split[/bold]")
    train, val, test = stratified_split(records, seed_ids)

    console.print(f"  Train: {len(train)}")
    console.print(f"  Val:   {len(val)}")
    console.print(f"  Test:  {len(test)} (incl. {len(seed_ids)} seeds)")

    # ── Write outputs ────────────────────────────────────────────────────────
    write_jsonl(train, DATASET_DIR / "train.jsonl")
    write_jsonl(val,   DATASET_DIR / "val.jsonl")
    write_jsonl(test,  DATASET_DIR / "test.jsonl")

    # Test NL-only and TMF921-only splits
    write_jsonl(
        [{"record_id": r["record_id"], "nl_intent": r["nl_intent"]} for r in test],
        DATASET_DIR / "test_nl_only.jsonl"
    )
    write_jsonl(
        [{"record_id": r["record_id"], "tmf921_intent": r["tmf921_intent"]} for r in test],
        DATASET_DIR / "test_tmf921_only.jsonl"
    )

    # Copy seeds
    if seeds:
        write_jsonl(seeds, DATASET_DIR / "seeds" / "gold_seeds.jsonl")

    # Write split sizes for metadata
    split_sizes = {
        "train": len(train),
        "val": len(val),
        "test": len(test),
        "total": len(records),
    }
    with open(DATASET_DIR / "split_sizes.json", "w") as f:
        json.dump(split_sizes, f, indent=2)

    console.print(f"\n[bold green]✓ Assembly complete[/bold green]")
    console.print(f"  Output directory: {DATASET_DIR}/")
    console.print(f"  Files: train.jsonl, val.jsonl, test.jsonl, test_nl_only.jsonl, test_tmf921_only.jsonl")


if __name__ == "__main__":
    main()
