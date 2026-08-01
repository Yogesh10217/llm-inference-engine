from prometheus_client import Counter, Gauge, Histogram

# Cost Metrics
provider_cost_total = Counter(
    "llm_provider_cost_total",
    "Total estimated cost of routing to a provider (in USD)",
    ["provider_id", "model_id"]
)

# Quality Metrics
provider_quality_score = Gauge(
    "llm_provider_quality_score",
    "Current quality score for a provider (0-100)",
    ["provider_id"]
)
feedback_total = Counter(
    "llm_feedback_total",
    "Total pieces of feedback received",
    ["provider_id", "model_id", "sentiment"]
)

# Adaptive Optimizer Metrics
provider_latency_ms = Gauge(
    "llm_provider_latency_ms",
    "EMA latency of a provider across windows",
    ["provider_id", "window"]
)
provider_success_rate = Gauge(
    "llm_provider_success_rate",
    "EMA success rate of a provider across windows",
    ["provider_id", "window"]
)
provider_failure_rate = Gauge(
    "llm_provider_failure_rate",
    "EMA failure rate of a provider across windows",
    ["provider_id", "window"]
)
provider_penalties_total = Counter(
    "llm_provider_penalties_total",
    "Total times a provider was penalized dynamically",
    ["provider_id", "reason"]
)

# Routing & Execution
routing_decisions_total = Counter(
    "llm_routing_decisions_total",
    "Total routing decisions made",
    ["provider_id", "model_id", "reason"]
)
routing_cache_hits = Counter(
    "llm_routing_cache_hits",
    "Total routing cache hits",
    ["cache_type"]
)
routing_cache_misses = Counter(
    "llm_routing_cache_misses",
    "Total routing cache misses",
    ["cache_type"]
)

# Traffic Management
canary_requests_total = Counter(
    "llm_canary_requests_total",
    "Total requests routed to canary instances",
    ["provider_id", "canary_id"]
)
ab_requests_total = Counter(
    "llm_ab_requests_total",
    "Total requests routed for A/B testing",
    ["experiment_id", "treatment_group", "provider_id"]
)
shadow_requests_total = Counter(
    "llm_shadow_requests_total",
    "Total background shadow routing requests fired",
    ["primary_provider", "shadow_provider"]
)
