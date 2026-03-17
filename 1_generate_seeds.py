#!/usr/bin/env python3
"""
Stage 1: Seed Generation
Generates 200 gold seed pairs (NL intent, TMF921 JSON-LD) using LLM.
Seeds become permanent members of the test set and few-shot examples.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, MofNCompleteColumn

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.llm.llama_client import get_client
from src.validation.tmf921_validator import validate_tmf921
from src.validation.nl_validator import validate_nl
from src.templates.metric_iris import SUB_DOMAINS

console = Console()
client = get_client()
MODEL = "Qwen3.5-35B-A3B"

SEED_DIR = Path("seeds")
SEED_DIR.mkdir(exist_ok=True)
CHECKPOINT = SEED_DIR / "progress.jsonl"
OUTPUT     = SEED_DIR / "gold_seeds.jsonl"
TARGET     = 200
MAX_RETRIES = 3
CONCURRENCY = 4

# Load seed system prompt
SEED_SYSTEM = Path("config/prompts/seed_system.txt").read_text()

# Personas to cycle through
PERSONAS = ["operator_engineer", "enterprise_customer", "vertical_industry", "natural"]

# Complexity levels to cycle through
COMPLEXITIES = ["L1", "L2", "L3", "L2"]  # Weighted toward L2


def load_checkpoint() -> list[dict]:
    if not CHECKPOINT.exists():
        return []
    with open(CHECKPOINT) as f:
        return [json.loads(l) for l in f if l.strip()]


def save_checkpoint(records: list[dict]):
    with open(CHECKPOINT, "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


def save_output(records: list[dict]):
    with open(OUTPUT, "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


async def generate_one_seed(
    sub_domain: str,
    sub_domain_name: str,
    persona: str,
    complexity: str,
    seed_idx: int,
    error_feedback: str = "",
) -> dict | None:
    """Generate a single seed pair using the LLM."""
    user_content = (
        f"Domain: {sub_domain} — {sub_domain_name}\n"
        f"Persona: {persona}\n"
        f"Complexity: {complexity} "
        f"({'1 expectation, 1-2 params' if complexity == 'L1' else '2 expectations, 3-5 params' if complexity == 'L2' else '3 expectations, 5+ params'})\n"
    )
    if error_feedback:
        user_content += f"\nPrevious attempt had these errors — fix them:\n{error_feedback}\n"

    user_content += "\nGenerate one pair. Output strictly valid JSON."

    try:
        resp = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SEED_SYSTEM},
                {"role": "user",   "content": user_content},
            ],
            max_tokens=2000,
            temperature=0.7,
            top_p=0.9,
            extra_body={"top_k": 40, "min_p": 0.0},
        )
        text = resp.choices[0].message.content.strip()

        # Try to extract JSON from the response
        # Sometimes the model wraps it in ```json ... ```
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()

        result = json.loads(text)

        # Validate structure
        tmf921 = result.get("tmf921_expression", result.get("tmf921_intent", {}))
        nl = result.get("nl_intent", "")

        if not nl or not tmf921:
            return None

        # Run Gate 1: TMF921 structural validation
        tmf921_valid, tmf921_errors = validate_tmf921({"tmf921_intent": tmf921})

        # Run Gate 2: NL quality validation
        nl_valid, nl_errors = validate_nl(nl)

        all_errors = tmf921_errors + nl_errors

        return {
            "nl_intent": nl,
            "tmf921_intent": tmf921,
            "valid": tmf921_valid and nl_valid,
            "errors": all_errors,
            "metadata": {
                "domain": sub_domain,
                "domain_name": sub_domain_name,
                "complexity_level": complexity,
                "persona": persona,
                "generation_method": "seed_llm",
                "is_seed": True,
            },
        }
    except json.JSONDecodeError as e:
        return {"valid": False, "errors": [f"JSON parse error: {e}"]}
    except Exception as e:
        return {"valid": False, "errors": [f"Generation error: {e}"]}


async def main():
    console.print("\n[bold cyan]═══ Stage 1: Seed Generation ═══[/bold cyan]\n")

    # Load existing progress
    records = load_checkpoint()
    if records:
        console.print(f"  Resuming from checkpoint: {len(records)} seeds already generated")

    # Calculate seeds per sub-domain (~8-9 each to reach 200)
    sub_domains = list(SUB_DOMAINS.items())
    seeds_per_sd = TARGET // len(sub_domains)  # ~8
    remainder = TARGET - seeds_per_sd * len(sub_domains)

    # Track which sub-domains we've completed
    completed_sds = set()
    for r in records:
        completed_sds.add(r["metadata"]["domain"])

    semaphore = asyncio.Semaphore(CONCURRENCY)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Generating seeds", total=TARGET, completed=len(records))

        for sd_idx, (sd_code, sd_name) in enumerate(sub_domains):
            if sd_code in completed_sds:
                continue

            # How many seeds for this sub-domain
            n = seeds_per_sd + (1 if sd_idx < remainder else 0)

            for i in range(n):
                if len(records) >= TARGET:
                    break

                persona = PERSONAS[i % len(PERSONAS)]
                complexity = COMPLEXITIES[i % len(COMPLEXITIES)]
                seed_idx = len(records) + 1

                # Retry loop
                error_feedback = ""
                for attempt in range(MAX_RETRIES):
                    async with semaphore:
                        result = await generate_one_seed(
                            sd_code, sd_name, persona, complexity,
                            seed_idx, error_feedback
                        )

                    if result and result.get("valid"):
                        record = {
                            "record_id": f"SEED-{seed_idx:05d}",
                            "nl_intent": result["nl_intent"],
                            "tmf921_intent": result["tmf921_intent"],
                            "metadata": result["metadata"],
                        }
                        records.append(record)
                        progress.update(task, completed=len(records))
                        break
                    elif result and result.get("errors"):
                        error_feedback = "\n".join(result["errors"])
                        console.print(f"    [dim]- Attempt {attempt+1} for {sd_code} failed: {error_feedback[:100]}...[/dim]")
                        progress.update(task, description=f"Generating seeds (retry {attempt+1} for {sd_code})")
                else:
                    # All retries failed — still add with a flag
                    console.print(f"  [red]✖ Seed {seed_idx} for {sd_code} failed after {MAX_RETRIES} retries[/red]")
                    record = {
                        "record_id": f"SEED-{seed_idx:05d}",
                        "nl_intent": result.get("nl_intent", "FAILED_GENERATION") if result else "FAILED_GENERATION",
                        "tmf921_intent": result.get("tmf921_intent", {}) if result else {},
                        "metadata": {
                            **(result.get("metadata", {}) if result else {}),
                            "domain": sd_code,
                            "domain_name": sd_name,
                            "needs_review": True,
                            "errors": result.get("errors", ["All retries failed"]) if result else ["All retries failed"]
                        },
                    }
                    records.append(record)
                    progress.update(task, completed=len(records))

                # Save checkpoint every 5 records
                if len(records) % 5 == 0:
                    save_checkpoint(records)

    # Final save
    save_checkpoint(records)

    # Filter to valid records and count
    valid_records = [r for r in records if not r.get("metadata", {}).get("needs_review")]
    flagged = len(records) - len(valid_records)

    save_output(records)

    console.print(f"\n[bold green]✓ Seed generation complete[/bold green]")
    console.print(f"  Total: {len(records)} seeds")
    console.print(f"  Valid: {len(valid_records)}")
    console.print(f"  Flagged for review: {flagged}")
    console.print(f"  Output: {OUTPUT}")


if __name__ == "__main__":
    asyncio.run(main())
