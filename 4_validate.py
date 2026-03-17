#!/usr/bin/env python3
"""
Stage 4: Validation Pipeline
Runs three sequential gates on all augmented records:
  Gate 1: TMF921 structural validation
  Gate 2: NL quality validation (jargon, length, language)
  Gate 3: Semantic alignment via LLM judge
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from datetime import datetime

from rich.console import Console
from rich.progress import Progress, BarColumn, MofNCompleteColumn, TextColumn

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.validation.tmf921_validator import validate_tmf921
from src.validation.nl_validator import validate_nl
from src.validation.alignment_validator import validate_alignment
from src.llm.llama_client import get_client

console = Console()

AUG_FILE    = Path("augmented/augmented.jsonl")
SEED_FILE   = Path("seeds/gold_seeds.jsonl")
VAL_DIR     = Path("validated")
VAL_DIR.mkdir(exist_ok=True)
OUTPUT      = VAL_DIR / "validated.jsonl"
REJECTED    = VAL_DIR / "rejected.jsonl"
CHECKPOINT  = VAL_DIR / "checkpoint.jsonl"
CONCURRENCY = 1


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def load_checkpoint() -> dict[str, dict]:
    """Return dict of records already validated, keyed by checkpoint key."""
    if not CHECKPOINT.exists():
        return {}
    results = {}
    with open(CHECKPOINT) as f:
        for l in f:
            if l.strip():
                try:
                    r = json.loads(l)
                    key = r.get("_checkpoint_key", "")
                    if key:
                        results[key] = r
                except json.JSONDecodeError:
                    continue
    return results


async def main():
    console.print("\n[bold cyan]═══ Stage 4: Validation Pipeline ═══[/bold cyan]\n")

    # Load all augmented records
    records = load_jsonl(AUG_FILE)
    console.print(f"  Loaded {len(records)} augmented records")

    # Also load seeds (they pass directly, already validated)
    seeds = load_jsonl(SEED_FILE) if SEED_FILE.exists() else []
    console.print(f"  Loaded {len(seeds)} seed records (pre-validated)")

    # ── Gate 1: TMF921 Structural ────────────────────────────────────────────
    console.print("\n[bold]Gate 1: TMF921 Structural Validation[/bold]")
    gate1_pass = []
    gate1_fail = 0

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(), MofNCompleteColumn(), console=console,
    ) as progress:
        task = progress.add_task("Gate 1", total=len(records))
        for r in records:
            valid, errors = validate_tmf921(r)
            if valid:
                gate1_pass.append(r)
            else:
                gate1_fail += 1
                r["_rejection_reason"] = f"Gate 1: {'; '.join(errors)}"
            progress.update(task, advance=1)

    console.print(f"  Pass: {len(gate1_pass)} | Fail: {gate1_fail}")

    # ── Gate 2: NL Quality ───────────────────────────────────────────────────
    console.print("\n[bold]Gate 2: NL Quality Validation[/bold]")
    gate2_pass = []
    gate2_fail = 0

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(), MofNCompleteColumn(), console=console,
    ) as progress:
        task = progress.add_task("Gate 2", total=len(gate1_pass))
        for r in gate1_pass:
            valid, errors = validate_nl(r["nl_intent"])
            if valid:
                gate2_pass.append(r)
            else:
                gate2_fail += 1
                r["_rejection_reason"] = f"Gate 2: {'; '.join(errors)}"
            progress.update(task, advance=1)

    console.print(f"  Pass: {len(gate2_pass)} | Fail: {gate2_fail}")

    # ── Gate 3: Semantic Alignment (LLM Judge) ───────────────────────────────────────────
    console.print("\n[bold]Gate 3: Semantic Alignment (LLM Judge)[/bold]")
    start_time = datetime.now()

    # Load checkpoint
    checkpoint_data = load_checkpoint()
    gate3_pass = list(checkpoint_data.values())
    processed_count = len(checkpoint_data)
    
    if processed_count > 0:
        console.print(f"  [green]Resuming from checkpoint: {processed_count} records already validated[/green]")

    # Identify remaining records
    def get_key(r):
        return f"{r.get('metadata',{}).get('source_template_id','')}-{r.get('metadata',{}).get('persona','')}"
    
    remaining_records = [r for r in gate2_pass if get_key(r) not in checkpoint_data]
    
    # Process in batches
    batch_size = 500
    gate3_fail = 0

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(), MofNCompleteColumn(), console=console,
    ) as progress:
        task = progress.add_task("Gate 3", total=len(gate2_pass))
        progress.update(task, completed=processed_count)

        for i in range(0, len(remaining_records), batch_size):
            batch = remaining_records[i:i+batch_size]

            # Run alignment validation concurrently
            semaphore = asyncio.Semaphore(CONCURRENCY)
            async def _validate_one(r):
                async with semaphore:
                    try:
                        r = await validate_alignment(r)
                    except Exception as e:
                        r.setdefault("metadata", {})
                        r["metadata"]["alignment_score"] = 0
                        r["metadata"]["alignment_verdict"] = "error"
                        console.print(f"  [yellow]⚠ Alignment error: {e}[/yellow]")
                    return r

            validated = await asyncio.gather(*[_validate_one(r) for r in batch])

            for r in validated:
                verdict = r.get("metadata", {}).get("alignment_verdict", "fail")
                if verdict == "pass":
                    gate3_pass.append(r)
                else:
                    gate3_fail += 1
                    r["_rejection_reason"] = (
                        f"Gate 3: score={r['metadata'].get('alignment_score', 0)}, "
                        f"verdict={verdict}"
                    )
                progress.update(task, advance=1)

            # Checkpoint after each batch
            with open(CHECKPOINT, "w") as f:
                for r in gate3_pass:
                    r_copy = {**r, "_checkpoint_key": f"{r.get('metadata',{}).get('source_template_id','')}-{r.get('metadata',{}).get('persona','')}"}
                    f.write(json.dumps(r_copy) + "\n")

    elapsed = (datetime.now() - start_time).total_seconds()
    console.print(f"  Pass: {len(gate3_pass)} | Fail: {gate3_fail}")
    console.print(f"  Time: {elapsed/60:.1f} minutes")

    # ── Combine with seeds ───────────────────────────────────────────────────
    all_valid = gate3_pass + seeds
    console.print(f"\n  Total valid records (incl. seeds): {len(all_valid)}")

    # ── Write outputs ────────────────────────────────────────────────────────
    with open(OUTPUT, "w") as f:
        for r in all_valid:
            # Clean up checkpoint keys
            r.pop("_checkpoint_key", None)
            f.write(json.dumps(r) + "\n")

    console.print(f"\n[bold green]✓ Validation complete[/bold green]")
    console.print(f"  Input:    {len(records)} augmented + {len(seeds)} seeds")
    console.print(f"  Gate 1:   {len(gate1_pass)} passed ({gate1_fail} rejected)")
    console.print(f"  Gate 2:   {len(gate2_pass)} passed ({gate2_fail} rejected)")
    console.print(f"  Gate 3:   {len(gate3_pass)} passed ({gate3_fail} rejected)")
    console.print(f"  Final:    {len(all_valid)} valid records")
    console.print(f"  Output:   {OUTPUT}")


if __name__ == "__main__":
    asyncio.run(main())
