# Production Monitoring & Alerting Specification

The engine exposes full Prometheus metrics at `/metrics`.

---

## Core Operational Dashboards
Grafana dashboard JSON is located at [`deploy/grafana/dashboards/production_overview.json`](file:///c:/Users/Yogesh%20E/OneDrive/Desktop/Manjus/llm-inference-engine/deploy/grafana/dashboards/production_overview.json).

### Key Panel Metrics
1. **API Throughput**: `rate(llm_engine_inference_api_requests_total[1m])`
2. **P50 / P95 / P99 Latency**: `histogram_quantile(0.95, sum(rate(llm_engine_inference_api_request_duration_seconds_bucket[5m])) by (le))`
3. **Queue Depth**: `llm_engine_queue_depth`
4. **Cache Hit Ratio**: `llm_engine_cache_hits_total / (hits + misses)`
5. **Streaming Sessions**: `llm_engine_active_streaming_sessions`

---

## Alerting Policies
Alert rules are defined in [`deploy/prometheus/alerts.yml`](file:///c:/Users/Yogesh%20E/OneDrive/Desktop/Manjus/llm-inference-engine/deploy/prometheus/alerts.yml). Alertmanager routes critical alerts to PagerDuty and warning alerts to Slack (`#alerts-llm-engine`).
