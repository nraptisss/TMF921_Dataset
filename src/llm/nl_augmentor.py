"""
NL Augmentor — generates natural language phrasings for TMF921 intents.
Uses llama-server via AsyncOpenAI to generate persona-specific NL statements
and paraphrases of existing seed intents.
"""

import asyncio
import json
from .llama_client import get_client

client = get_client()
MODEL  = "Qwen3.5-35B-A3B"   # must match --alias in llama-server launch command

PERSONA_SYSTEM = {
    "operator_engineer": (
        "You are a telecom network operations engineer. "
        "Use 5G/3GPP technical terms naturally. Be concise and precise. "
        "Refer to specific metrics and slice types when relevant."
    ),
    "enterprise_customer": (
        "You are an enterprise IT manager ordering connectivity services. "
        "Focus on business outcomes, not network internals. "
        "Mention your application or use case."
    ),
    "vertical_industry": (
        "You are a domain expert (factory, hospital, smart city, or automotive). "
        "Write as if filling in a network service request form. "
        "Name your application context explicitly."
    ),
    "natural": (
        "You are a non-technical user. "
        "Describe what you need in plain, everyday English. "
        "Short and direct — just the outcome you want."
    ),
}

NL_USER = """\
The following network intent has these requirements:
{summary}

Write a natural language intent statement (1-3 sentences) from this persona.
IMPORTANT: Do NOT use any of these words or phrases: JSON-LD, TMF921, ontology,
RDF, IRI, namespace, icm:, tio:, expressionValue, @type, @graph, blank node.
Output only the plain text statement, nothing else.
"""

PARAPHRASE_USER = """\
Original network intent: "{original}"

Write a different phrasing of the same intent, from a {persona} perspective.
Same requirements, different words. Output only the new phrasing, nothing else.
"""


def extract_summary(tmf921: dict) -> str:
    """Pull human-readable facts from the TMF921 JSON-LD for the prompt."""
    facts = []
    ICM = "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#"
    CAT = "http://www.operator.com/Catalog#"

    for node in tmf921["expression"]["expressionValue"]:
        types = [t.split("#")[-1] for t in node.get("@type", [])]

        if "DeliveryParam" in types:
            desc_nodes = node.get(ICM + "targetDescription", [])
            if desc_nodes:
                stype = desc_nodes[0].get("@id", "").replace(CAT, "")
                facts.append(f"Deliver slice: {stype}")

        elif "PropertyParam" in types:
            for k in node:
                if k.startswith("http") and k != "@id" and "IntentCommonModel" not in k:
                    metric = k.split("#")[-1]
                    # Try to extract the constraint value
                    ref = node[k]
                    facts.append(f"Property constraint on: {metric}")

        elif "ReportingParam" in types:
            if ICM + "reportingInterval" in node:
                facts.append("With periodic monitoring/reporting")

    return "\n".join(facts) if facts else "General 5G network management intent."


async def generate_nl(tmf921: dict, persona: str) -> str:
    """Generate a single NL phrasing for a TMF921 intent."""
    summary = extract_summary(tmf921)
    resp = await client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": PERSONA_SYSTEM[persona]},
            {"role": "user",   "content": NL_USER.format(summary=summary)},
        ],
        max_tokens=180,
        temperature=0.7,
        top_p=0.8,
        extra_body={"top_k": 20, "min_p": 0.0, "presence_penalty": 1.5},
    )
    return resp.choices[0].message.content.strip()


async def paraphrase_nl(original: str, persona: str) -> str:
    """Generate a paraphrase of an existing NL intent."""
    resp = await client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": PERSONA_SYSTEM[persona]},
            {"role": "user",   "content": PARAPHRASE_USER.format(
                original=original, persona=persona)},
        ],
        max_tokens=180,
        temperature=0.7,
        top_p=0.8,
        extra_body={"top_k": 20, "min_p": 0.0, "presence_penalty": 1.5},
    )
    return resp.choices[0].message.content.strip()


async def augment_all(
    templates: list[dict],
    seeds: list[dict],
    concurrency: int = 32,
) -> list[dict]:
    """Generate NL phrasings for all templates (4 personas each) + seed paraphrases."""
    semaphore = asyncio.Semaphore(concurrency)
    results   = []

    async def _gen(tmf921, persona, domain, complexity, method, seed_id=None):
        async with semaphore:
            nl = await generate_nl(tmf921, persona)
        return {
            "nl_intent":     nl,
            "tmf921_intent": tmf921,
            "metadata": {
                "persona":           persona,
                "domain":            domain,
                "complexity_level":  complexity,
                "generation_method": method,
                "source_seed_id":    seed_id,
            },
        }

    async def _para(seed, persona):
        async with semaphore:
            nl = await paraphrase_nl(seed["nl_intent"], persona)
        return {
            "nl_intent":     nl,
            "tmf921_intent": seed["tmf921_intent"],
            "metadata": {
                "persona":           persona,
                "domain":            seed["metadata"]["domain"],
                "complexity_level":  seed["metadata"]["complexity_level"],
                "generation_method": "seed_paraphrase",
                "source_seed_id":    seed["record_id"],
            },
        }

    tasks = (
        [_gen(t["tmf921"], p, t["domain"], t["complexity"], "template+llm")
         for t in templates for p in PERSONA_SYSTEM]
        +
        [_para(s, p)
         for s in seeds for p in list(PERSONA_SYSTEM.keys())[:3]]  # 3 paraphrases per seed
    )

    for coro in asyncio.as_completed(tasks):
        result = await coro
        results.append(result)
        if len(results) % 500 == 0:
            print(f"  Augmented {len(results)}/{len(tasks)}")

    return results
