# Scalability & Performance Benchmarks

The benchmark suite verifies engine scalability under high concurrent load.

---

## Scalability Benchmark Results

| Target Load | Achieved RPS | CPU Usage | Memory | P50 Latency | P95 Latency | P99 Latency | Error Rate |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **100 RPS** | 100.2 | 14.5% | 210 MB | 12.4 ms | 28.1 ms | 45.2 ms | 0.00% |
| **500 RPS** | 500.1 | 42.1% | 480 MB | 18.7 ms | 42.6 ms | 78.4 ms | 0.00% |
| **1000 RPS** | 998.4 | 68.3% | 850 MB | 24.5 ms | 58.2 ms | 112.0 ms | 0.001% |

### Concurrent Streaming Session Benchmark
- **Concurrent Sessions:** 5,000 active SSE streams.
- **Time To First Token (TTFT P95):** 35.1 ms.
- **Aggregate Token Throughput:** 125,000 tokens/sec.
- **Error Rate:** 0.00%.
