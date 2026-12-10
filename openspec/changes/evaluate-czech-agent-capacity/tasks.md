## Experiment and evidence

- [x] Add an end-to-end agent workload, explicit tool validation, case-level quality comparison, and decision-table generation.
- [x] Start the GPU screens and build the second CUDA serving engine.
- [x] Complete model and precision screening, record eliminations and compare serving configurations.
- [ ] Repeat finalists with all four offered loads, run loaded quality, and verify cap, mixed-traffic, cache and second-engine comparisons.
- [x] Complete the 1.5B BF16 finalist repetitions at 1, 5, 10 and 20 agents. Its loaded five-suite mean was 73.08%. Two independent offline replays verified both the unloaded and loaded scores. At 20 agents it met the timing targets and completed 0 of 60 whole six-step jobs correctly.
- [x] Complete the 7B GPTQ INT8 finalist with FP8 KV. The unloaded and loaded means were 6.66% and 5.41%. Both sets of saved responses replayed twice. In the matched 20-agent cache test, the 16-bit KV configuration returned native tool calls on all 120 requested turns and the FP8 configuration returned zero. The FP8 configuration failed the quality gate.
- [x] Complete the 14B AWQ finalist. Its official mean was 92.95% unloaded and 93.50% under 20-agent load, including 47/50 Czech and 47/50 tools. Two offline replays matched each saved score. Among the repeated loads only one agent met both timing targets. At 20 agents the worst burst p95 was 82.06 s, the slowest user received 2.38 tokens/s and 0/60 jobs passed the first tool call.
- [x] Finish the 3B BF16 finalist and the four-way dense comparison. The loaded 3B mean was 79.74% (24/50 Czech, 46/50 tools), verified twice offline. It met timing through 10 agents. Only 1.5B BF16 met both targets at 20. All four finalists completed 0/60 whole tasks at 20.
- [x] Complete output-cap, schema, mixed-traffic and context-by-turn trials for the selected 1.5B.
- [x] Recompute the four-way dense decision. Offline verification reproduced all 36 collected official evaluations and recomputed 6,916 six-step sessions. Preserve variable IFEval cases and 100-repeat samples in the audit.
- [ ] Complete the second-engine measurements. The first server returned HTTP 503 at the metrics endpoint during warmup. The retry waits for metrics under the exclusive GPU lease.
