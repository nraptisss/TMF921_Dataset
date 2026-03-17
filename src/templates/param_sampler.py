"""
Parameter sampler — generates domain-specific TMF921 intent objects.
Each domain (D1-D7) has a dedicated sampler function that builds
structurally valid intents using IntentBuilder.
"""

import random
from .intent_builder import IntentBuilder, PropertyParam
from .metric_iris import METRIC_IRIS, SLICE_TYPES, REPORTING_EVENTS_ALL


def sample_for_domain(domain: str, complexity: str, rng: random.Random) -> dict:
    """Generate a TMF921 intent object for the given domain and complexity."""
    builder = IntentBuilder()
    dispatch = {
        "D1": _sample_slicing,   "D2": _sample_qos,
        "D3": _sample_coverage,  "D4": _sample_energy,
        "D5": _sample_mobility,  "D6": _sample_security,
        "D7": _sample_edge,
    }
    key = domain[:2]
    return dispatch[key](builder, domain, complexity, rng)


def _reporting(builder, rng, complexity):
    """Conditionally add a ReportingExpectation based on complexity."""
    if complexity in ("L2", "L3") or rng.random() > 0.4:
        interval = rng.choice([5, 10, 15, 30])
        k        = rng.randint(2, 4)
        events   = rng.sample(REPORTING_EVENTS_ALL, k=k)
        builder.add_reporting_expectation(interval, events)


def _sample_slicing(builder, domain, complexity, rng):
    slice_type = rng.choice(SLICE_TYPES)
    builder.add_delivery_expectation(slice_type)
    params = []
    if complexity in ("L2", "L3"):
        lat = rng.randint(1, 20) if "URLLC" in slice_type else rng.randint(10, 150)
        params.append(PropertyParam(METRIC_IRIS["latency"], "atMost", f"'{lat} ms'"))
        dl = rng.choice([50, 100, 200, 500, 1000, 5000])
        params.append(PropertyParam(METRIC_IRIS["expDataRateDL"], "atLeast", f"'{dl} Mbps'"))
    if complexity == "L3":
        avail = round(rng.uniform(99.9, 99.9999), 4)
        params.append(PropertyParam(METRIC_IRIS["availability"], "atLeast", f"'{avail} %'"))
        ues = rng.choice([100, 500, 1000, 5000, 10000])
        params.append(PropertyParam(METRIC_IRIS["numberofUEs"], "atMost", f"'{ues}'"))
    if params:
        builder.add_property_expectation(params)
    _reporting(builder, rng, complexity)
    return builder.build(context="Network Slicing")


def _sample_qos(builder, domain, complexity, rng):
    params = []
    if "D2.1" in domain or complexity in ("L1", "L2", "L3"):
        lat = rng.choice([1, 2, 5, 10, 20, 50, 100])
        params.append(PropertyParam(METRIC_IRIS["latency"], "atMost", f"'{lat} ms'"))
    if "D2.2" in domain or complexity in ("L2", "L3"):
        dl = rng.choice([10, 50, 100, 500, 1000])
        params.append(PropertyParam(METRIC_IRIS["expDataRateDL"], "atLeast", f"'{dl} Mbps'"))
        ul = rng.choice([5, 20, 50, 100, 500])
        params.append(PropertyParam(METRIC_IRIS["expDataRateUL"], "atLeast", f"'{ul} Mbps'"))
    if "D2.3" in domain or complexity == "L3":
        per_exp = rng.choice(["1e-5", "1e-4", "1e-3"])
        params.append(PropertyParam(METRIC_IRIS["packetErrorRate"], "atMost", f"'{per_exp}'"))
    if "D2.4" in domain or complexity == "L3":
        avail = round(rng.uniform(99.5, 99.9999), 4)
        params.append(PropertyParam(METRIC_IRIS["availability"], "atLeast", f"'{avail} %'"))
    if "D2.5" in domain:
        jitter = rng.choice([1, 2, 5, 10])
        params.append(PropertyParam(METRIC_IRIS["jitter"], "atMost", f"'{jitter} ms'"))
    if not params:
        lat = rng.choice([5, 10, 20])
        params.append(PropertyParam(METRIC_IRIS["latency"], "atMost", f"'{lat} ms'"))
    builder.add_property_expectation(params)
    _reporting(builder, rng, complexity)
    return builder.build(context="QoS Management")


def _sample_coverage(builder, domain, complexity, rng):
    params = []
    if "D3.1" in domain or complexity in ("L1", "L2", "L3"):
        area = round(rng.uniform(0.1, 50.0), 2)
        params.append(PropertyParam(METRIC_IRIS["coverageArea"], "atLeast", f"'{area} km2'"))
    if "D3.4" in domain or complexity in ("L2", "L3"):
        density = rng.choice([100, 1000, 10000, 100000])
        params.append(PropertyParam(METRIC_IRIS["numberofUEs"], "atLeast", f"'{density}'"))
    if "D3.2" in domain or complexity == "L3":
        dl = rng.choice([100, 500, 1000, 2000])
        params.append(PropertyParam(METRIC_IRIS["expDataRateDL"], "atLeast", f"'{dl} Mbps'"))
    if not params:
        params.append(PropertyParam(METRIC_IRIS["coverageArea"], "atLeast", "'1.0 km2'"))
    builder.add_property_expectation(params)
    _reporting(builder, rng, complexity)
    return builder.build(context="Coverage and Capacity")


def _sample_energy(builder, domain, complexity, rng):
    params = []
    if "D4.1" in domain:
        power = rng.choice([100, 200, 400, 600, 800])
        params.append(PropertyParam(METRIC_IRIS["powerConsumption"], "atMost", f"'{power} W'"))
    if "D4.3" in domain or complexity in ("L2", "L3"):
        eff_exp = rng.choice(["1e7", "1e8", "5e8"])
        params.append(PropertyParam(METRIC_IRIS["energyEfficiency"], "atLeast", f"'{eff_exp} bit/J'"))
    if not params:
        params.append(PropertyParam(METRIC_IRIS["powerConsumption"], "atMost", "'500 W'"))
    builder.add_property_expectation(params)
    _reporting(builder, rng, complexity)
    return builder.build(context="Energy Efficiency")


def _sample_mobility(builder, domain, complexity, rng):
    params = []
    if "D5.1" in domain or complexity in ("L1", "L2", "L3"):
        rate = rng.choice([95, 98, 99, 99.5])
        params.append(PropertyParam(METRIC_IRIS["handoverSuccessRate"], "atLeast", f"'{rate} %'"))
    if "D5.2" in domain or complexity in ("L2", "L3"):
        mobility = rng.choice(["stationary", "pedestrian", "vehicular", "high-speed"])
        params.append(PropertyParam(METRIC_IRIS["ueMobilityLevel"], "value", f"'{mobility}'"))
    if "D5.3" in domain or complexity == "L3":
        lat = rng.choice([5, 10, 20])
        params.append(PropertyParam(METRIC_IRIS["latency"], "atMost", f"'{lat} ms'"))
    if not params:
        params.append(PropertyParam(METRIC_IRIS["handoverSuccessRate"], "atLeast", "'98 %'"))
    builder.add_property_expectation(params)
    _reporting(builder, rng, complexity)
    return builder.build(context="Mobility Management")


def _sample_security(builder, domain, complexity, rng):
    slice_type = rng.choice(["Slice_NEST_URLLC", "Slice_NEST_eMBB", "Slice_NEST_Industrial"])
    builder.add_delivery_expectation(slice_type)
    params = []
    if "D6.1" in domain:
        params.append(PropertyParam(METRIC_IRIS["missionCritical"], "value", "'Yes'"))
    if "D6.2" in domain or complexity in ("L2", "L3"):
        params.append(PropertyParam(METRIC_IRIS["packetErrorRate"], "atMost", "'1e-6'"))
    if complexity == "L3":
        params.append(PropertyParam(METRIC_IRIS["availability"], "atLeast", "'99.999 %'"))
    if params:
        builder.add_property_expectation(params)
    _reporting(builder, rng, complexity)
    return builder.build(context="Security and Isolation")


def _sample_edge(builder, domain, complexity, rng):
    params = []
    if "D7.3" in domain or complexity in ("L1", "L2", "L3"):
        lat = rng.choice([1, 2, 5, 10, 20])
        params.append(PropertyParam(METRIC_IRIS["latencyUFPToApp"], "atMost", f"'{lat} ms'"))
    if "D7.1" in domain or complexity in ("L2", "L3"):
        dl = rng.choice([100, 500, 1000])
        params.append(PropertyParam(METRIC_IRIS["expDataRateDL"], "atLeast", f"'{dl} Mbps'"))
    if complexity == "L3":
        avail = round(rng.uniform(99.9, 99.9999), 4)
        params.append(PropertyParam(METRIC_IRIS["availability"], "atLeast", f"'{avail} %'"))
    if not params:
        params.append(PropertyParam(METRIC_IRIS["latencyUFPToApp"], "atMost", "'5 ms'"))
    builder.add_delivery_expectation("Slice_NEST_eMBB")
    builder.add_property_expectation(params)
    _reporting(builder, rng, complexity)
    return builder.build(context="Edge Computing")
