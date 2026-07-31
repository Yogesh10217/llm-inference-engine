# Enterprise Production Operations Guide (Phase 4.5)

This guide provides operational standards for running the **LLM Inference Engine** in mission-critical enterprise environments.

---

## High Availability & Resilience Architecture

```
                       [ Ingress Controller ]
                                 │
                 ┌───────────────┴───────────────┐
                 ▼                               ▼
       Gateway Pod (Node A)            Gateway Pod (Node B)
                 │                               │
                 └───────────────┬───────────────┘
                                 ▼
                    [ Redis Cache Cluster / HPA ]
                                 │
                                 ▼
                     [ Leader Scheduler Lease ]
```

### Production Guarantees
- **Pod Disruption Budget (PDB)**: Guarantees `minAvailable: 2` gateway pods during node upgrades.
- **Horizontal Pod Autoscaler (HPA)**: Dynamically scales replicas between 3 and 20 based on CPU (70%) and Memory (80%) thresholds.
- **Circuit Breaking & Failover**: Automatic failover across multi-provider backends upon downstream timeout or error spikes.
