#!/usr/bin/env python3
"""
Stage 3: NL Augmentation
Generates ~11,000 NL phrasings via LLM:
- 4 persona variants per template (2,500 × 4 = 10,000)
- 3 paraphrases per seed (200 × 3 = 600)
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from datetime import datetime

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, MofNCompleteColumn
from tqdm import tqdm

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.llm.nl_augmentor import generate_nl, paraphrase_nl, PERSONA_SYSTEM
from src.llm.llama_client import get_client

console = Console()

TEMPLATE_FILE = Path("templates/templates.jsonl")
SEED_FILE     = Path("seeds/gold_seeds.jsonl")
AUG_DIR       = Path("augmented")
AUG_DIR.mkdir(exist_ok=True)
CHECKPOINT    = AUG_DIR / "checkpoint.jsonl"
OUTPUT        = AUG_DIR / "augmented.jsonl"
CONCURRENCY   = 32


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def load_checkpoint() -> list[dict]:
    if not CHECKPOINT.exists():
        return []
    with open(CHECKPOINT) as f:
        return [json.loads(l) for l in f if l.strip()]


def save_checkpoint(records: list[dict]):
    with open(CHECKPOINT, "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


async def main():
    console.print("\n[bold cyan]═══ Stage 3: NL Augmentation ═══[/bold cyan]\n")

    # Load templates and seeds
    templates = load_jsonl(TEMPLATE_FILE)
    seeds = load_jsonl(SEED_FILE)
    if not seeds:
        seeds = load_jsonl(Path("seeds/progress.jsonl"))
    
    # Filter only valid seeds
    seeds = [s for s in seeds if not s.get("metadata", {}).get("needs_review")]
    
    console.print(f"  Loaded {len(templates)} templates and {len(seeds)} valid seeds")

    # Load checkpoint
    results = load_checkpoint()
    completed_keys = set()
    for r in results:
        key = (
            r.get("metadata", {}).get("source_template_id", "")
            or r.get("metadata", {}).get("source_seed_id", ""),
            r.get("metadata", {}).get("persona", ""),
            r.get("metadata", {}).get("generation_method", ""),
        )
        completed_keys.add(key)

    if results:
        console.print(f"  Resuming from checkpoint: {len(results)} records already generated")

    personas = list(PERSONA_SYSTEM.keys())
    semaphore = asyncio.Semaphore(CONCURRENCY)
    errors = 0

    # Build task list
    tasks_to_run = []

    # Template augmentation: 4 personas per template
    for t in templates:
        for persona in personas:
            key = (t["template_id"], persona, "template+llm")
            if key in completed_keys:
                continue
            tasks_to_run.append(("template", t, persona))

    # Seed paraphrases: 3 personas per seed
    for s in seeds:
        for persona in personas[:3]:
            key = (s["record_id"], persona, "seed_paraphrase")
            if key in completed_keys:
                continue
            tasks_to_run.append(("seed", s, persona))

    total_tasks = len(tasks_to_run)
    console.print(f"  Tasks remaining: {total_tasks}")
    console.print(f"  Concurrency: {CONCURRENCY}")
    console.print(f"  Estimated total calls: {len(templates)*4 + len(seeds)*3}")

    if total_tasks == 0:
        console.print("  [green]All augmentation already complete![/green]")
        # Write output
        with open(OUTPUT, "w") as f:
            for r in results:
                f.write(json.dumps(r) + "\n")
        return

    async def process_template(template, persona):
        nonlocal errors
        try:
            async with semaphore:
                nl = await generate_nl(template["tmf921"], persona)
            return {
                "nl_intent":     nl,
                "tmf921_intent": template["tmf921"],
                "metadata": {
                    "persona":             persona,
                    "domain":              template["domain"],
                    "domain_name":         template.get("domain_name", ""),
                    "complexity_level":    template["complexity"],
                    "generation_method":   "template+llm",
                    "source_template_id":  template["template_id"],
                    "source_seed_id":      None,
                },
            }
        except Exception as e:
            errors += 1
            console.print(f"  [red]Error generating NL for {template['template_id']}/{persona}: {e}[/red]")
            return None

    async def process_seed(seed, persona):
        nonlocal errors
        try:
            async with semaphore:
                nl = await paraphrase_nl(seed["nl_intent"], persona)
            return {
                "nl_intent":     nl,
                "tmf921_intent": seed["tmf921_intent"],
                "metadata": {
                    "persona":             persona,
                    "domain":              seed["metadata"]["domain"],
                    "domain_name":         seed["metadata"].get("domain_name", ""),
                    "complexity_level":    seed["metadata"]["complexity_level"],
                    "generation_method":   "seed_paraphrase",
                    "source_template_id":  None,
                    "source_seed_id":      seed["record_id"],
                },
            }
        except Exception as e:
            errors += 1
            console.print(f"  [red]Error paraphrasing {seed['record_id']}/{persona}: {e}[/red]")
            return None

    # Run all tasks
    coros = []
    for task_type, item, persona in tasks_to_run:
        if task_type == "template":
            coros.append(process_template(item, persona))
        else:
            coros.append(process_seed(item, persona))

    completed = 0
    checkpoint_interval = 200
    start_time = datetime.now()

    console.print(f"\n  Starting augmentation at {start_time.strftime('%H:%M:%S')}...\n")

    for coro in asyncio.as_completed(coros):
        result = await coro
        if result:
            results.append(result)
        completed += 1

        if completed % 100 == 0:
            elapsed = (datetime.now() - start_time).total_seconds()
            rate = completed / elapsed if elapsed > 0 else 0
            remaining = (total_tasks - completed) / rate if rate > 0 else 0
            console.print(
                f"  Progress: {completed}/{total_tasks} "
                f"({completed/total_tasks*100:.1f}%) — "
                f"{rate:.1f} req/s — "
                f"ETA: {remaining/60:.1f} min"
            )

        if completed % checkpoint_interval == 0:
            save_checkpoint(results)

    # Final save
    save_checkpoint(results)
    with open(OUTPUT, "w") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")

    elapsed = (datetime.now() - start_time).total_seconds()
    console.print(f"\n[bold green]✓ NL augmentation complete[/bold green]")
    console.print(f"  Total records: {len(results)}")
    console.print(f"  Errors: {errors}")
    console.print(f"  Time: {elapsed/60:.1f} minutes")
    console.print(f"  Output: {OUTPUT}")


if __name__ == "__main__":
    asyncio.run(main())
