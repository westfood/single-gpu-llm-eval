# Qwen2.5-14B FP8 standalone measurements

The PDF covers the four completed single-user chat workloads and the standalone 10- and 20-agent runs on the L40S. The reference predates the end of the concurrent quality run. It gives no official capacity verdict. [Two-page report](../../../../reports/pdf/qwen-14b-fp8-reference.pdf)

To reproduce the tables from the repository root, run the following in a fresh output directory.

```sh
src=eval-outputs/published/assignment/qwen-14b-fp8-reference
out=$(mktemp -d)
tar -xzf "$src/measurements.tar.gz" -C "$out"
python3 scripts/finalist_delivery.py "$out/measurements" "$out/report" --reference --notes "$src/report-notes.json"
diff "$src/deployment.json" "$out/report/deployment.json"
bash scripts/print-report.sh "$out/report"
```

The archive contains per-request timing, session events, GPU samples, chat inputs, the streamed ticket checks, model and launch configuration, checkpoint revision and the engine log lines used for the VRAM reconciliation.
