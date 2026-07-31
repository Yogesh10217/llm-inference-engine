# Incident Response & On-Call Playbook

---

## Severity 1: Downstream Provider Outage
1. **Symptom**: `ProviderOutage` alert fires in PagerDuty.
2. **Action**: Verify automated failover state via `python deploy/scripts/ops/ops.py diagnose`.
3. **Remediation**: Adjust routing provider weights via `PUT /v1/routing/policies` if manual override is necessary.

## Severity 2: High Queue Backlog (>500 requests)
1. **Symptom**: `RequestQueueBacklog` alert fires.
2. **Action**: Check HPA scaling status: `kubectl get hpa`.
3. **Remediation**: Scale gateway deployment manually: `kubectl scale deployment/llm-engine-gateway --replicas=15`.
