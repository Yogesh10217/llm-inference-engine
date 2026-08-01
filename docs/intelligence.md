# AI Gateway Intelligence (Phase 4.7)

The Intelligence module transforms the static inference gateway into an intelligent AI Gateway capable of making real-time routing decisions based on latency, cost, quality, provider health, business policies, experimentation, and historical performance.

## Architecture

The routing pipeline leverages a `DecisionEngine` which implements the `RoutingStrategy` interface. It orchestrates several specialized sub-engines:

- **PolicyEngine**: Rule-based overrides (e.g., Enterprise -> OpenAI).
- **ExperimentEngine**: A/B Testing configurations and sticky assignments.
- **CanaryEngine**: Fractional rollouts with automatic rollback triggers.
- **CostEngine**: Estimates request costs and enforces budget constraints.
- **QualityEngine**: Aggregates human-in-the-loop feedback into a 0-100 quality score.
- **AdaptiveOptimizer**: Calculates EMA for latency and success rate over 1m, 5m, 15m, 1h, 24h windows.
- **ProviderRanker**: Calculates a dynamic score using customizable `ProviderScorePolicy` weights.
- **ShadowRoutingEngine**: Duplicates requests to a secondary provider asynchronously for comparison.
- **FeedbackEngine**: Stores human feedback and updates quality scores.
- **RoutingHistoryService**: Persists routing decisions with configurable retention.

## Decision Flow

1. Determine all available providers for the requested model from the `ModelCatalog`.
2. Filter out providers that are `Unavailable` or in `Maintenance` via `ProviderHealthTracker`.
3. Check `PolicyEngine` for hard overrides (cascading from Request > Experiment > User > Workspace > Org > System Default).
4. Check `ExperimentEngine` for active A/B tests.
5. Check `CanaryEngine` for active fractional rollouts.
6. Enforce budget limits via `CostEngine`.
7. Determine tenant tier dynamically via `SubscriptionService` and `PlanService`.
8. Rank remaining providers via `ProviderRanker` (Cost, Latency, Quality, Health, Success).
9. Persist the decision asynchronously via `RoutingHistoryService`.

## Observability

Intelligence metrics are exported via Prometheus. The following metric families are defined in `app/intelligence/metrics.py`:

| Metric | Type | Description |
|--------|------|-------------|
| `llm_provider_cost_total` | Counter | Total estimated cost per provider/model |
| `llm_provider_quality_score` | Gauge | Current quality score per provider |
| `llm_feedback_total` | Counter | Total feedback pieces received |
| `llm_provider_latency_ms` | Gauge | EMA latency per provider/window |
| `llm_provider_success_rate` | Gauge | EMA success rate per provider/window |
| `llm_provider_failure_rate` | Gauge | EMA failure rate per provider/window |
| `llm_provider_penalties_total` | Counter | Dynamic penalty events |
| `llm_routing_decisions_total` | Counter | Total routing decisions by reason |
| `llm_routing_cache_hits` | Counter | Routing cache hits |
| `llm_routing_cache_misses` | Counter | Routing cache misses |
| `llm_canary_requests_total` | Counter | Canary traffic counter |
| `llm_ab_requests_total` | Counter | A/B test traffic counter |
| `llm_shadow_requests_total` | Counter | Shadow routing counter |

Metrics are available via the standard `/metrics` Prometheus scrape endpoint exposed by the observability layer. There is no separate `/v1/intelligence/metrics` application endpoint; Prometheus is the single source of truth for operational metrics.

## REST API Reference

The `/v1/intelligence` router provides full admin access:

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/v1/intelligence/providers` | List all providers in the model catalog |
| `GET` | `/v1/intelligence/models` | List all models and their lifecycles |
| `GET` | `/v1/intelligence/provider-health` | Get health states for all providers |
| `GET` | `/v1/intelligence/provider-ranking` | Get live provider rankings with component scores |
| `GET` | `/v1/intelligence/experiments` | List A/B experiments |
| `POST` | `/v1/intelligence/experiments` | Create an experiment |
| `PATCH` | `/v1/intelligence/experiments/{id}` | Update an experiment |
| `GET` | `/v1/intelligence/canary` | List canary rollout configs |
| `PATCH` | `/v1/intelligence/canary` | Update canary config |
| `GET` | `/v1/intelligence/feedback` | Get recent provider feedback |
| `POST` | `/v1/intelligence/feedback` | Submit provider feedback |
| `GET` | `/v1/intelligence/history` | Get routing decision history |
| `GET` | `/v1/intelligence/policies` | List routing policies |

### Provider Ranking Response Format

`GET /v1/intelligence/provider-ranking` returns rankings grouped by model, with each provider entry containing:

```json
{
  "provider_id": "openai",
  "score": 85.50,
  "estimated_cost": 0.001500,
  "health_state": "healthy",
  "quality_score": 80.00,
  "latency_ms": 150.25,
  "success_rate": 99.50
}
```

- `score`: Composite score (0-100) from `ProviderRanker` using `ProviderScorePolicy` weights.
- `estimated_cost`: Cost estimate from `CostEngine`.
- `health_state`: Current state from `ProviderHealthTracker` (`healthy`, `degraded`, `unavailable`, `maintenance`).
- `quality_score`: Feedback-driven score from `QualityEngine` (0-100).
- `latency_ms`: EMA latency (1-minute window) from `AdaptiveOptimizer`. `null` if no traffic recorded.
- `success_rate`: EMA success rate (1-minute window) from `AdaptiveOptimizer`. `null` if no traffic recorded.

## CLI Commands

The `llm-engine intelligence` command group provides CLI access:
```bash
llm-engine intelligence providers       # List providers from catalog
llm-engine intelligence scores          # List provider rankings and scores
llm-engine intelligence experiments     # List A/B experiments
llm-engine intelligence canary          # List canary rollouts
llm-engine intelligence feedback        # List recent feedback
llm-engine intelligence history         # List routing decision history
llm-engine intelligence policies        # List routing policies
llm-engine intelligence provider-health # List provider health states
```

All commands support `--format` flag with options: `json`, `yaml`, `table`, `markdown`.
