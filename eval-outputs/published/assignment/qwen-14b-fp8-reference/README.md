# Qwen2.5-14B FP8 measurements

The PDF covers the four completed single-user chat workloads and the standalone 10- and 20-agent runs on the L40S. During the concurrent quality run the five-suite mean was 92.55%, including 45/50 Czech and 48/50 tool cases. Twenty sessions were active for 99.98% of the scoring window. The standalone 10- and 20-agent runs both missed the speed targets. The reference leaves the lower-load capacity boundary open. [Scores and overlap](loaded-quality.json) [Two-page report](../../../../reports/pdf/qwen-14b-fp8-reference.pdf)

To reproduce the tables from the repository root, run the following in a fresh output directory.

```sh
src=eval-outputs/published/assignment/qwen-14b-fp8-reference
out=$(mktemp -d)
tar -xzf "$src/measurements.tar.gz" -C "$out"
python3 scripts/finalist_delivery.py "$out/measurements" "$out/report" --reference --notes "$src/report-notes.json"
diff "$src/deployment.json" "$out/report/deployment.json"
bash scripts/print-report.sh "$out/report"
```

The archive contains per-request timing, session events, GPU samples, the full five-suite scorer output, scoring window, chat inputs, the streamed ticket checks, model and launch configuration, checkpoint revision and the engine log lines used for the VRAM reconciliation.
