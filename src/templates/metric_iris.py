"""
TMF921 metric IRIs, parameter ranges, slice types, and reporting events.
Constants used throughout the pipeline for generating valid TMF921 JSON-LD objects.
"""

# ── Namespace prefixes ────────────────────────────────────────────────────────
ICM = "http://tio.models.tmforum.org/tio/v1.0.0/IntentCommonModel#"
MET = "http://www.sdo2.org/TelecomMetrics/Version_1.0#"
SLI = "http://io.irc.huawei.com/Io/v1.0.0/SliceExtensionModel#"

# ── Metric IRI map ────────────────────────────────────────────────────────────
METRIC_IRIS = {
    "latency":              MET + "latency",
    "throughputDL":         SLI + "throughputDL",
    "throughputUL":         SLI + "throughputUL",
    "expDataRateDL":        SLI + "expDataRateDL",
    "expDataRateUL":        SLI + "expDataRateUL",
    "availability":         MET + "availability",
    "packetErrorRate":      SLI + "packetErrorRate",
    "numberofUEs":          SLI + "numberofUEs",
    "areaTrafficDL":        SLI + "areaTrafficDL",
    "areaTrafficUL":        SLI + "areaTrafficUL",
    "ueMobilityLevel":      SLI + "ueMobilityLevel",
    "missionCritical":      SLI + "missionCritical",
    "SLA5QI":               SLI + "SLA5QI",
    "latencyUFPToApp":      SLI + "latencyFromUFPToApplicationServer",
    "nssiId":               SLI + "nssiId",
    "nssiName":             SLI + "nssiName",
    "nsiId":                SLI + "nsiId",
    "numberofPDUSession":   SLI + "numberofPDUSession",
    "packetSize":           SLI + "packetSize",
    "V2XCommunicationMode": SLI + "V2XCommunicationMode",
    "jitter":               MET + "jitter",
    "powerConsumption":     MET + "powerConsumption",
    "energyEfficiency":     MET + "energyEfficiency",
    "handoverSuccessRate":  MET + "handoverSuccessRate",
    "coverageArea":         MET + "coverageArea",
}

# ── Parameter ranges ──────────────────────────────────────────────────────────
PARAM_RANGES = {
    "latency_ms":             (1, 300),
    "e2e_latency_ms":         (1, 100),
    "ue_to_server_latency_ms":(1, 50),
    "downlink_mbps":          (1, 10000),
    "uplink_mbps":            (0.5, 5000),
    "availability_pct":       (95.0, 99.9999),
    "packet_error_rate":      (1e-6, 1e-2),
    "connected_devices_km2":  (10, 1_000_000),
    "ue_count":               (1, 50_000),
    "reporting_interval_min": (1, 60),
    "max_power_watts":        (10, 1000),
    "energy_per_bit_bpj":     (1e6, 1e9),
    "coverage_area_km2":      (0.01, 100),
    "coverage_radius_m":      (10, 5000),
}

# ── Slice types ───────────────────────────────────────────────────────────────
SLICE_TYPES = [
    "Slice_NEST_eMBB",
    "Slice_NEST_URLLC",
    "Slice_NEST_mMTC",
    "Slice_NEST_V2X",
    "Slice_NEST_Industrial",
    "Slice_NEST_Healthcare",
]

# ── Reporting events ──────────────────────────────────────────────────────────
REPORTING_EVENTS_ALL = [
    "ReportingIntervalExpired",
    "StateComplies",
    "StateDegrades",
    "IntentRejected",
    "HandlingEnded",
    "UpdateRejected",
    "UpdateFinished",
]

# ── Sub-domain registry ──────────────────────────────────────────────────────
SUB_DOMAINS = {
    "D1.1": "eMBB slice provisioning",
    "D1.2": "URLLC slice provisioning",
    "D1.3": "mMTC slice provisioning",
    "D1.4": "Slice modification",
    "D1.5": "Slice lifecycle",
    "D2.1": "Latency guarantees",
    "D2.2": "Throughput guarantees",
    "D2.3": "Packet error rate / reliability",
    "D2.4": "Availability / uptime SLA",
    "D2.5": "Jitter bounds",
    "D3.1": "Coverage area specification",
    "D3.2": "Capacity boost",
    "D3.3": "Cell load balancing",
    "D3.4": "UE density / connection count",
    "D4.1": "Base station power budget",
    "D4.2": "Network energy consumption target",
    "D4.3": "Energy-per-bit efficiency",
    "D5.1": "Seamless handover targets",
    "D5.2": "UE mobility level specification",
    "D5.3": "High-speed mobility",
    "D6.1": "Slice isolation requirement",
    "D6.2": "Traffic encryption mandate",
    "D6.3": "User privacy / identity protection",
    "D7.1": "MEC service deployment",
    "D7.2": "Task offload requirement",
    "D7.3": "Edge-to-server latency constraint",
}
