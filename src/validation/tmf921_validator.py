"""
Gate 1: TMF921 Structural Validator.
Validates that a TMF921 intent object has correct structure,
required fields, valid JSON-LD, and proper expectation types.
"""

from pyld import jsonld

ICM_INTENT = "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#Intent"
ICM_EXP_TYPES = {
    "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#DeliveryExpectation",
    "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#PropertyExpectation",
    "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#ReportingExpectation",
}


def validate_tmf921(record: dict) -> tuple[bool, list[str]]:
    """Validate a TMF921 intent object for structural correctness.

    Args:
        record: A dict containing either a 'tmf921_intent' key or the intent directly.

    Returns:
        (is_valid, list_of_errors)
    """
    errors = []
    intent = record.get("tmf921_intent", record)

    # Check required top-level fields
    for f in ["id", "name", "expression", "@type", "lifecycleStatus"]:
        if f not in intent:
            errors.append(f"Missing required field: {f}")

    # Check expression type
    expr = intent.get("expression", {})
    expr_type = expr.get("@type")
    if isinstance(expr_type, list):
        expr_type = expr_type[0] if expr_type else None
    
    # Allow both local name and full IRI
    ICM_EXP_VAL_TYPE = "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#JsonLdExpression"
    if expr_type not in ["JsonLdExpression", ICM_EXP_VAL_TYPE]:
        errors.append(f"expression.@type must be JsonLdExpression (found {expr_type})")

    # Check expressionValue is a non-empty list
    ev = expr.get("expressionValue")
    if not isinstance(ev, list) or not ev:
        errors.append("expressionValue must be a non-empty list")
        return False, errors

    # Validate JSON-LD parsability
    try:
        jsonld.expand({"@graph": ev})
    except Exception as e:
        errors.append(f"JSON-LD parse error: {e}")
        return False, errors

    # Check for required node types
    all_types = set()
    for node in ev:
        node_types = node.get("@type", [])
        if isinstance(node_types, str):
            all_types.add(node_types)
        elif isinstance(node_types, list):
            all_types.update(node_types)
            
    if ICM_INTENT not in all_types:
        errors.append(f"No node with @type {ICM_INTENT} found. Found types: {sorted(list(all_types))}")
    if not all_types.intersection(ICM_EXP_TYPES):
        errors.append("No Expectation node found")

    return len(errors) == 0, errors
