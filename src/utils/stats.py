"""
Dataset statistics and analysis utilities.
Computes quality and diversity metrics for the generated dataset.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path


def compute_stats(records: list[dict]) -> dict:
    """Compute comprehensive dataset statistics.

    Args:
        records: List of dataset records.

    Returns:
        Dict with all computed metrics.
    """
    n = len(records)
    if n == 0:
        return {"total_records": 0}

    # Domain distribution
    domain_counts = Counter(r["metadata"]["domain"][:2] for r in records)
    subdomain_counts = Counter(r["metadata"]["domain"] for r in records)

    # Complexity distribution
    complexity_counts = Counter(r["metadata"]["complexity_level"] for r in records)

    # Persona distribution
    persona_counts = Counter(r["metadata"]["persona"] for r in records)

    # NL length stats
    nl_lengths = [len(r["nl_intent"]) for r in records]
    nl_word_counts = [len(r["nl_intent"].split()) for r in records]

    # Alignment scores
    alignment_scores = [
        r["metadata"].get("alignment_score", 0)
        for r in records
        if "alignment_score" in r.get("metadata", {})
    ]

    # Expectation type analysis
    ICM = "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#"
    exp_type_counts = Counter()
    has_reporting = 0
    for r in records:
        ev = r["tmf921_intent"]["expression"]["expressionValue"]
        record_types = set()
        for node in ev:
            for t in node.get("@type", []):
                short = t.split("#")[-1]
                if short in ("DeliveryExpectation", "PropertyExpectation", "ReportingExpectation"):
                    record_types.add(short)
        for t in record_types:
            exp_type_counts[t] += 1
        if "ReportingExpectation" in record_types:
            has_reporting += 1

    # Generation method distribution
    method_counts = Counter(r["metadata"].get("generation_method", "unknown") for r in records)

    # Metric IRI coverage
    metric_iris_used = set()
    for r in records:
        ev = r["tmf921_intent"]["expression"]["expressionValue"]
        for node in ev:
            for k in node:
                if k.startswith("http") and k not in ("@id", "@type"):
                    if "IntentCommonModel" not in k:
                        metric_iris_used.add(k)

    stats = {
        "total_records": n,
        "domain_distribution": dict(domain_counts),
        "subdomain_distribution": dict(subdomain_counts),
        "complexity_distribution": dict(complexity_counts),
        "persona_distribution": dict(persona_counts),
        "nl_char_length": {
            "mean": sum(nl_lengths) / n,
            "min": min(nl_lengths),
            "max": max(nl_lengths),
            "std": (sum((x - sum(nl_lengths)/n)**2 for x in nl_lengths) / n) ** 0.5,
        },
        "nl_word_count": {
            "mean": sum(nl_word_counts) / n,
            "min": min(nl_word_counts),
            "max": max(nl_word_counts),
        },
        "expectation_type_distribution": dict(exp_type_counts),
        "records_with_reporting_pct": round(has_reporting / n * 100, 2),
        "generation_method_distribution": dict(method_counts),
        "unique_metric_iris_used": len(metric_iris_used),
        "metric_iris_list": sorted(list(metric_iris_used)),
    }

    if alignment_scores:
        stats["alignment_score"] = {
            "mean": sum(alignment_scores) / len(alignment_scores),
            "distribution": dict(Counter(alignment_scores)),
        }

    return stats


def write_metadata(stats: dict, output_path: str, split_sizes: dict = None):
    """Write dataset metadata card."""
    metadata = {
        "dataset_name": "NL-TMF921 Intent Translation Dataset",
        "version": "1.0",
        "description": "Synthetic paired (Natural Language, TMF921 JSON-LD) intent dataset "
                       "for 5G/6G autonomous network management.",
        "statistics": stats,
    }
    if split_sizes:
        metadata["splits"] = split_sizes

    with open(output_path, "w") as f:
        json.dump(metadata, f, indent=2)
