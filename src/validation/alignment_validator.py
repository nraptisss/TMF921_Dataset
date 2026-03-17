"""
Gate 3: Semantic Alignment Validator via LLM Judge.
Uses the LLM to score how well a natural language intent
matches the requirements expressed in the TMF921 JSON-LD object.
"""

import asyncio
import json
from src.llm.llama_client import get_client
from src.llm.nl_augmentor import extract_summary

client = get_client()
MODEL  = "Qwen3.5-35B-A3B"

JUDGE_SYS = """\
You are a strict evaluator. Score whether the NL intent correctly represents
the given 5G network intent requirements.

Scoring rubric:
5 = NL fully captures all requirements; nothing added, nothing missing
4 = NL captures main requirements; minor omissions (e.g. reporting interval)
3 = NL captures primary intent; secondary constraints missing
2 = Partial match; significant requirements missing or contradicted
1 = NL does not correspond to the requirements

Output ONLY valid JSON: {"score": <1-5>, "verdict": "pass" or "fail", "issues": []}
Verdict "pass" if score >= 3.
"""

JUDGE_USER = """\
NL Intent: "{nl}"

Network requirements (extracted):
{summary}

Score the alignment.
"""


async def validate_alignment(record: dict) -> dict:
    """Score semantic alignment between NL intent and TMF921 requirements.

    Args:
        record: Dict with 'nl_intent', 'tmf921_intent', and 'metadata' keys.

    Returns:
        The record with alignment_score and alignment_verdict added to metadata.
    """
    nl      = record["nl_intent"]
    tmf921  = record["tmf921_intent"]
    summary = extract_summary(tmf921)

    resp = await client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": JUDGE_SYS},
            {"role": "user",   "content": JUDGE_USER.format(nl=nl, summary=summary)},
        ],
        max_tokens=120,
        temperature=0.0,
        extra_body={"top_k": 20, "min_p": 0.0},
    )
    text = resp.choices[0].message.content.strip()
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        result = {"score": 1, "verdict": "fail", "issues": ["judge parse error"]}

    record["metadata"]["alignment_score"]   = result.get("score", 1)
    record["metadata"]["alignment_verdict"] = result.get("verdict", "fail")
    return record


async def validate_alignment_batch(records: list[dict], concurrency: int = 32) -> list[dict]:
    """Score alignment for a batch of records concurrently."""
    semaphore = asyncio.Semaphore(concurrency)

    async def _one(r):
        async with semaphore:
            return await validate_alignment(r)

    return await asyncio.gather(*[_one(r) for r in records])
