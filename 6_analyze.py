#!/usr/bin/env python3
"""
Stage 6: Analysis
Computes quality and diversity metrics, generates plots,
and writes the dataset metadata card.
"""

import json
import os
import sys
from pathlib import Path
from collections import Counter

from rich.console import Console
from rich.table import Table

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.utils.stats import compute_stats, write_metadata

console = Console()

DATASET_DIR  = Path("dataset")
ANALYSIS_DIR = Path("analysis")
ANALYSIS_DIR.mkdir(exist_ok=True)


def load_jsonl(path: Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def generate_plots(all_records: list[dict]):
    """Generate distribution plots for the dataset."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import seaborn as sns
        sns.set_theme(style="whitegrid")
    except ImportError:
        console.print("  [yellow]⚠ matplotlib/seaborn not available, skipping plots[/yellow]")
        return

    # ── Domain Distribution ──────────────────────────────────────────────────
    domain_counts = Counter(r["metadata"]["domain"][:2] for r in all_records)
    fig, ax = plt.subplots(figsize=(10, 6))
    domains = sorted(domain_counts.keys())
    counts = [domain_counts[d] for d in domains]
    domain_names = {
        "D1": "Network\nSlicing", "D2": "QoS/SLA",
        "D3": "Coverage\n& Capacity", "D4": "Energy",
        "D5": "Mobility", "D6": "Security",
        "D7": "Edge/MEC",
    }
    labels = [f"{d}\n{domain_names.get(d, d)}" for d in domains]
    bars = ax.bar(labels, counts, color=sns.color_palette("husl", len(domains)))
    ax.set_title("Domain Distribution", fontsize=14, fontweight="bold")
    ax.set_ylabel("Record Count")
    for bar, count in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 20,
                str(count), ha="center", va="bottom", fontsize=10)
    plt.tight_layout()
    plt.savefig(ANALYSIS_DIR / "domain_distribution.png", dpi=150)
    plt.close()

    # ── Complexity Distribution ──────────────────────────────────────────────
    complexity_counts = Counter(r["metadata"]["complexity_level"] for r in all_records)
    fig, ax = plt.subplots(figsize=(8, 6))
    comp_keys = sorted(complexity_counts.keys())
    comp_vals = [complexity_counts[c] for c in comp_keys]
    ax.pie(comp_vals, labels=comp_keys, autopct="%1.1f%%",
           colors=sns.color_palette("pastel", len(comp_keys)),
           startangle=90)
    ax.set_title("Complexity Level Distribution", fontsize=14, fontweight="bold")
    plt.tight_layout()
    plt.savefig(ANALYSIS_DIR / "complexity_distribution.png", dpi=150)
    plt.close()

    # ── Persona Distribution ─────────────────────────────────────────────────
    persona_counts = Counter(r["metadata"]["persona"] for r in all_records)
    fig, ax = plt.subplots(figsize=(10, 6))
    personas = sorted(persona_counts.keys())
    p_counts = [persona_counts[p] for p in personas]
    bars = ax.barh(personas, p_counts, color=sns.color_palette("muted", len(personas)))
    ax.set_title("Persona Distribution", fontsize=14, fontweight="bold")
    ax.set_xlabel("Record Count")
    for bar, count in zip(bars, p_counts):
        ax.text(bar.get_width() + 10, bar.get_y() + bar.get_height()/2,
                str(count), ha="left", va="center", fontsize=10)
    plt.tight_layout()
    plt.savefig(ANALYSIS_DIR / "persona_distribution.png", dpi=150)
    plt.close()

    # ── NL Length Distribution ───────────────────────────────────────────────
    nl_lengths = [len(r["nl_intent"].split()) for r in all_records]
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.hist(nl_lengths, bins=30, color="steelblue", edgecolor="white", alpha=0.8)
    ax.set_title("NL Intent Word Count Distribution", fontsize=14, fontweight="bold")
    ax.set_xlabel("Word Count")
    ax.set_ylabel("Frequency")
    mean_len = sum(nl_lengths) / len(nl_lengths)
    ax.axvline(mean_len, color="red", linestyle="--", label=f"Mean: {mean_len:.1f}")
    ax.legend()
    plt.tight_layout()
    plt.savefig(ANALYSIS_DIR / "nl_length_distribution.png", dpi=150)
    plt.close()

    # ── Alignment Score Distribution ─────────────────────────────────────────
    scores = [r["metadata"].get("alignment_score", 0) for r in all_records
              if "alignment_score" in r.get("metadata", {})]
    if scores:
        fig, ax = plt.subplots(figsize=(8, 6))
        score_counts = Counter(scores)
        score_keys = sorted(score_counts.keys())
        score_vals = [score_counts[k] for k in score_keys]
        ax.bar([str(k) for k in score_keys], score_vals,
               color=sns.color_palette("RdYlGn", len(score_keys)))
        ax.set_title("Alignment Score Distribution", fontsize=14, fontweight="bold")
        ax.set_xlabel("Score")
        ax.set_ylabel("Count")
        plt.tight_layout()
        plt.savefig(ANALYSIS_DIR / "alignment_scores.png", dpi=150)
        plt.close()

    # ── Sub-domain heatmap ───────────────────────────────────────────────────
    subdomain_counts = Counter(r["metadata"]["domain"] for r in all_records)
    if len(subdomain_counts) > 1:
        fig, ax = plt.subplots(figsize=(14, 6))
        sds = sorted(subdomain_counts.keys())
        vals = [subdomain_counts[sd] for sd in sds]
        bars = ax.bar(sds, vals, color=sns.color_palette("viridis", len(sds)))
        ax.set_title("Sub-Domain Distribution", fontsize=14, fontweight="bold")
        ax.set_xlabel("Sub-Domain")
        ax.set_ylabel("Record Count")
        plt.xticks(rotation=45, ha="right")
        plt.tight_layout()
        plt.savefig(ANALYSIS_DIR / "subdomain_distribution.png", dpi=150)
        plt.close()

    console.print(f"  Plots saved to {ANALYSIS_DIR}/")


def main():
    console.print("\n[bold cyan]═══ Stage 6: Analysis ═══[/bold cyan]\n")

    # Load all splits
    all_records = []
    split_sizes = {}
    for split in ["train", "val", "test"]:
        path = DATASET_DIR / f"{split}.jsonl"
        if path.exists():
            records = load_jsonl(path)
            all_records.extend(records)
            split_sizes[split] = len(records)
            console.print(f"  Loaded {split}: {len(records)} records")

    if not all_records:
        console.print("[red]No dataset files found![/red]")
        return

    console.print(f"  Total: {len(all_records)} records")

    # ── Compute stats ────────────────────────────────────────────────────────
    console.print("\n[bold]Computing statistics...[/bold]")
    stats = compute_stats(all_records)

    # ── Display summary table ─────────────────────────────────────────────────
    table = Table(title="Dataset Quality Metrics", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_column("Target", style="yellow")

    table.add_row("Total Records", str(stats["total_records"]), "~10,000")
    table.add_row("Domains Covered", str(len(stats["domain_distribution"])), "7")
    table.add_row("Sub-Domains Covered", str(len(stats.get("subdomain_distribution", {}))), "24")
    table.add_row("NL Char Length (mean)", f"{stats['nl_char_length']['mean']:.1f}", "—")
    table.add_row("NL Word Count (mean)", f"{stats['nl_word_count']['mean']:.1f}", "25 ± 15")
    table.add_row("Records with Reporting", f"{stats['records_with_reporting_pct']:.1f}%", "≥55%")
    table.add_row("Unique Metric IRIs", str(stats["unique_metric_iris_used"]), ">80% coverage")

    if "alignment_score" in stats:
        table.add_row(
            "Alignment Score (mean)",
            f"{stats['alignment_score']['mean']:.2f}",
            "≥3.5"
        )

    # Persona balance
    persona_dist = stats.get("persona_distribution", {})
    for p, count in sorted(persona_dist.items()):
        pct = count / stats["total_records"] * 100
        table.add_row(f"Persona: {p}", f"{count} ({pct:.1f}%)", "~25%")

    console.print(table)

    # ── Generate plots ────────────────────────────────────────────────────────
    console.print("\n[bold]Generating plots...[/bold]")
    generate_plots(all_records)

    # ── Write metadata card ──────────────────────────────────────────────────
    write_metadata(stats, str(DATASET_DIR / "metadata.json"), split_sizes)
    console.print(f"\n  Metadata written to {DATASET_DIR / 'metadata.json'}")

    # ── Write analysis summary ───────────────────────────────────────────────
    with open(ANALYSIS_DIR / "summary.json", "w") as f:
        json.dump(stats, f, indent=2)
    console.print(f"  Analysis summary written to {ANALYSIS_DIR / 'summary.json'}")

    console.print(f"\n[bold green]✓ Analysis complete[/bold green]")


if __name__ == "__main__":
    main()
