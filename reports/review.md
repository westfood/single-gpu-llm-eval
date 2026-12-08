# Five-minute review opening

**0:00–0:45 · Question**. Can one GPU serve an interactive user and twenty long, stateful conversations? Separate the capacity of an individual request from aggregate throughput and from answer correctness.

**0:45–1:40 · Deployment**. Explain the choice of a small BF16 model and a full-precision KV cache. The weights occupy 2.88 GiB and each active token costs 28,672 bytes of cache. Show the difference between reserved memory and live occupancy.

**1:40–2:50 · Capacity**. Show M = 20 under the 2 s p95 and 15 tok/s per-user targets. At twenty, prefix returned 569.2 aggregate tokens/s with p95 TTFT 1.50 s. Recall passed in 20 of 20 sessions. Count capped outputs separately.

**2:50–4:05 · Trade-offs**. Compare prefix reuse, the eight-sequence limit and the smaller prefill budget against the same seed histories. The full-load quality change was +0.52 percentage points. Show the weakest individual suite as well as the mean.

**4:05–5:00 · Decision**. The engine queued requests while GPU utilization peaked near saturation and the cache retained headroom. The evidence points to prefill and scheduling pressure before KV exhaustion. Explain how requiring uncapped replies affects the measured capacity, explain natural versus fixed-length chat measurements and outline scaling to 100 users.
## Panel discussion

- **Model, precision and double VRAM.** The 1.5B checkpoint uses 2.88 GiB. At 20 independent 16k histories the measured architecture's KV estimate is 8.54 GiB. At twice the physical memory, the same 88% fraction gives 79.18 GiB. For 14B AWQ, 9.29 GiB of weights and 58.59 GiB of BF16 KV would leave 11.30 GiB of that estimate for overhead and transient allocations. This is a fit estimate. Throughput needs a hardware measurement.
- **Bottleneck.** The engine queued requests while GPU utilization peaked near saturation and the cache retained headroom. The evidence points to prefill and scheduling pressure before KV exhaustion. Compare cache occupancy, step latency and queue samples before attributing a slowdown to memory.
- **Double context.** With an unchanged KV budget sized for twenty independent 16k histories, doubling to 32k leaves room for ten such histories. The selected engine actually exposes 35.56 GiB of KV blocks, and twenty 32k histories on this architecture would use roughly 17.09 GiB before replies and block rounding. Memory alone therefore gives no reliable user-facing capacity prediction. Keep the 32,768 total-token cap and the reply reserve in the calculation. Measure service time under the doubled workload.
- **Untrusted inputs.** Prompt wording or keyword filters alone cannot establish trust. Keep credentials outside model context, authorize tool actions outside the model, scope access by user and log operational metadata with redaction. These are design considerations. No security bonus is claimed.
- **Continuous operation.** Set per-user quotas, bounded queues and admission control. Track time to first output, per-user generation speed, failures, caps and Czech quality. Provide health checks, isolation, credential rotation and a tested rollback. Add replicas with session affinity and test failover under representative load.
