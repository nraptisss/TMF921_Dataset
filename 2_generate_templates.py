#!/usr/bin/env python3
"""
Stage 2: Template Engine
Programmatically generates 2,500 structurally valid TMF921 intent objects.
Zero LLM involvement — zero hallucination risk on the structured side.
"""

import json
import os
import random
import sys
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, BarColumn, MofNCompleteColumn, TextColumn

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.templates.param_sampler import sample_for_domain
from src.templates.metric_iris import SUB_DOMAINS
from src.validation.tmf921_validator import validate_tmf921

console = Console()

TEMPLATE_DIR = Path("templates")
TEMPLATE_DIR.mkdir(exist_ok=True)
OUTPUT = TEMPLATE_DIR / "templates.jsonl"
TARGET = 2500

# Domain distribution targets
DOMAIN_TARGETS = {
    "D1": 0.25,  # 625
    "D2": 0.22,  # 550
    "D3": 0.13,  # 325
    "D4": 0.08,  # 200
    "D5": 0.10,  # 250
    "D6": 0.10,  # 250
    "D7": 0.12,  # 300
}

# Complexity distribution targets
COMPLEXITY_WEIGHTS = {
    "L1": 0.30,
    "L2": 0.40,
    "L3": 0.20,
    "L4": 0.10,
}


def get_sub_domains_for_domain(domain_prefix: str) -> list[str]:
    """Get all sub-domain codes for a given domain prefix."""
    return [sd for sd in SUB_DOMAINS if sd.startswith(domain_prefix)]


def main():
    console.print("\n[bold cyan]═══ Stage 2: Template Engine ═══[/bold cyan]\n")

    rng = random.Random(42)  # Reproducible
    templates = []
    validation_errors = 0

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Generating templates", total=TARGET)

        for domain_prefix, target_pct in DOMAIN_TARGETS.items():
            domain_count = int(TARGET * target_pct)
            sub_domains = get_sub_domains_for_domain(domain_prefix)

            if not sub_domains:
                console.print(f"  [yellow]⚠ No sub-domains for {domain_prefix}[/yellow]")
                continue

            # Distribute across sub-domains
            per_sd = domain_count // len(sub_domains)
            sd_remainder = domain_count - per_sd * len(sub_domains)

            for sd_idx, sd_code in enumerate(sub_domains):
                n = per_sd + (1 if sd_idx < sd_remainder else 0)

                for i in range(n):
                    # Sample complexity with target distribution
                    complexity = rng.choices(
                        list(COMPLEXITY_WEIGHTS.keys()),
                        weights=list(COMPLEXITY_WEIGHTS.values()),
                        k=1,
                    )[0]

                    # Handle L4 (bundle) — generate two linked intents
                    if complexity == "L4":
                        # For L4, generate a primary L2 intent
                        complexity = "L2"

                    tmf921 = sample_for_domain(sd_code, complexity, rng)

                    # Validate
                    valid, errors = validate_tmf921(tmf921)
                    if not valid:
                        console.print(f"  [red]✗ Validation failed for {sd_code}: {errors}[/red]")
                        validation_errors += 1
                        continue

                    template = {
                        "template_id": f"TPL-{len(templates)+1:05d}",
                        "tmf921": tmf921,
                        "domain": sd_code,
                        "domain_name": SUB_DOMAINS[sd_code],
                        "complexity": complexity,
                    }
                    templates.append(template)
                    progress.update(task, completed=len(templates))

    # Write output
    with open(OUTPUT, "w") as f:
        for t in templates:
            f.write(json.dumps(t) + "\n")

    console.print(f"\n[bold green]✓ Template generation complete[/bold green]")
    console.print(f"  Total templates: {len(templates)}")
    console.print(f"  Validation errors: {validation_errors}")
    console.print(f"  Output: {OUTPUT}")

    # Domain distribution summary
    from collections import Counter
    domain_dist = Counter(t["domain"][:2] for t in templates)
    console.print("\n  Domain distribution:")
    for d in sorted(domain_dist):
        pct = domain_dist[d] / len(templates) * 100
        console.print(f"    {d}: {domain_dist[d]} ({pct:.1f}%)")

    complexity_dist = Counter(t["complexity"] for t in templates)
    console.print("\n  Complexity distribution:")
    for c in sorted(complexity_dist):
        pct = complexity_dist[c] / len(templates) * 100
        console.print(f"    {c}: {complexity_dist[c]} ({pct:.1f}%)")


if __name__ == "__main__":
    main()
