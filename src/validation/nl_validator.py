"""
Gate 2: NL Quality Validator.
Checks that natural language intent statements meet quality standards:
- Minimum/maximum length
- No banned jargon leakage (JSON-LD, TMF921, ontology terms)
- No unfilled template placeholders
- English language detection
"""

import re
from langdetect import detect

BANNED = [
    "json-ld", "turtle rdf", "ontology", "tmf921", "expressionvalue",
    "icm:", "tio:", "intentcommonmodel", "hasexpectation", "@graph",
    "@type", "_:b", "blank node", "rdf", "sparql", "iri:", "namespace"
]


def validate_nl(nl: str) -> tuple[bool, list[str]]:
    """Validate an NL intent statement for quality.

    Args:
        nl: The natural language intent string.

    Returns:
        (is_valid, list_of_errors)
    """
    errors = []
    nl_lower = nl.lower()

    if len(nl) < 10:    errors.append("NL too short (<10 chars)")
    if len(nl) > 600:   errors.append("NL too long (>600 chars)")
    for term in BANNED:
        if term in nl_lower:
            errors.append(f"Banned jargon leaked: '{term}'")
    if re.search(r'\{[a-z_]+\}', nl):
        errors.append("Unfilled template placeholder")
    try:
        if detect(nl) != "en":
            errors.append("Non-English")
    except Exception:
        pass

    return len(errors) == 0, errors
