"""
IntentBuilder — Programmatic TMF921 JSON-LD intent construction.
Produces structurally valid TMF921 intent objects with zero LLM involvement.
"""

import uuid
from dataclasses import dataclass
from typing import Optional

BASE_IRI = "http://example.org/intents#"
ICM      = "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#"
TIME     = "http://www.w3.org/2006/time#"
CAT      = "http://www.operator.com/Catalog#"


@dataclass
class PropertyParam:
    metric_iri: str    # full IRI from METRIC_IRIS
    constraint: str    # "atMost" | "atLeast" | "value" | "isAnyOf"
    value: str         # e.g. "'12 ms'" or "'99.9 %'"


class IntentBuilder:

    def __init__(self, intent_id: Optional[str] = None):
        self.intent_id      = intent_id or f"Intent_{uuid.uuid4().hex[:8]}"
        self.intent_iri     = BASE_IRI + self.intent_id
        self._nodes: list   = []
        self._bn_counter    = 0
        self._exp_iris: list = []

    # ── helpers ──────────────────────────────────────────────────────────────

    def _bn(self) -> str:
        bn = f"_:b{self._bn_counter}"
        self._bn_counter += 1
        return bn

    def _iri(self, name: str) -> str:
        return BASE_IRI + name

    # ── expectation builders ─────────────────────────────────────────────────

    def add_delivery_expectation(self, slice_type_suffix: str) -> "IntentBuilder":
        exp_iri   = self._iri(f"{self.intent_id}_Exp_delivery")
        param_iri = self._iri(f"{self.intent_id}_Param_sliceType")
        target_bn = self._bn()
        self._exp_iris.append(exp_iri)
        self._nodes += [
            {
                "@id":          exp_iri,
                "@type":        [ICM + "DeliveryExpectation"],
                ICM + "target": [{"@id": target_bn}],
                ICM + "params": [{"@id": param_iri}],
            },
            {
                "@id":                        param_iri,
                "@type":                      [ICM + "DeliveryParam"],
                ICM + "targetDescription":    [{"@id": CAT + slice_type_suffix}],
            },
        ]
        return self

    def add_property_expectation(self, params: list[PropertyParam]) -> "IntentBuilder":
        exp_iri    = self._iri(f"{self.intent_id}_Exp_property")
        target_bn  = self._bn()
        param_iris = []
        self._exp_iris.append(exp_iri)

        for i, p in enumerate(params):
            param_iri = self._iri(f"{self.intent_id}_Param_prop_{i}")
            val_bn    = self._bn()
            param_iris.append(param_iri)
            self._nodes += [
                {
                    "@id":           param_iri,
                    "@type":         [ICM + "PropertyParam"],
                    p.metric_iri:    [{"@id": val_bn}],
                },
                {
                    "@id":                 val_bn,
                    ICM + p.constraint:    [{"@value": p.value}],
                },
            ]

        self._nodes.insert(0, {
            "@id":          exp_iri,
            "@type":        [ICM + "PropertyExpectation"],
            ICM + "target": [{"@id": target_bn}],
            ICM + "params": [{"@id": iri} for iri in param_iris],
        })
        return self

    def add_reporting_expectation(
        self,
        interval_minutes: int,
        events: list[str],          # short names e.g. "StateComplies"
    ) -> "IntentBuilder":
        exp_iri      = self._iri(f"{self.intent_id}_Exp_reporting")
        interval_iri = self._iri(f"{self.intent_id}_Param_interval")
        events_iri   = self._iri(f"{self.intent_id}_Param_events")
        duration_bn  = self._bn()
        self._exp_iris.append(exp_iri)
        self._nodes += [
            {
                "@id":          exp_iri,
                "@type":        [ICM + "ReportingExpectation"],
                ICM + "target": [{"@id": self.intent_iri}],
                ICM + "params": [{"@id": interval_iri}, {"@id": events_iri}],
            },
            {
                "@id":                       interval_iri,
                "@type":                     [ICM + "ReportingParam"],
                ICM + "reportingInterval":   [{"@id": duration_bn}],
            },
            {
                "@id":                            duration_bn,
                "@type":                          [TIME + "Duration"],
                TIME + "numericDuration":         [{"@value": f"'{interval_minutes}'"}],
                TIME + "temporalUnit":            [{"@id": TIME + "unitMinute"}],
            },
            {
                "@id":                    events_iri,
                "@type":                  [ICM + "ReportingParam"],
                ICM + "reportingEvent":   [{"@id": ICM + e} for e in events],
            },
        ]
        return self

    # ── final build ───────────────────────────────────────────────────────────

    def build(self, name="", description="", context="") -> dict:
        intent_node = {
            "@id":                    self.intent_iri,
            "@type":                  [ICM + "Intent"],
            ICM + "hasExpectation":   [{"@id": iri} for iri in self._exp_iris],
        }
        expression_value = [intent_node] + self._nodes

        return {
            "id":               self.intent_id,
            "href":             f"https://mycsp.com:8080/tmf-api/intentManagement/v5/intent/{self.intent_id}",
            "name":             name or self.intent_id,
            "description":      description,
            "context":          context,
            "lifecycleStatus":  "Active",
            "version":          "1.0",
            "priority":         "1",
            "isBundle":         False,
            "creationDate":     "2024-01-01T00:00:00.000Z",
            "lastUpdate":       "2024-01-01T00:00:00.000Z",
            "statusChangeDate": "2024-01-01T00:00:00.000Z",
            "expression": {
                "@type":        "JsonLdExpression",
                "@baseType":    "Expression",
                "iri":          "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel/",
                "expressionValue": expression_value,
            },
            "@type": "Intent",
        }
