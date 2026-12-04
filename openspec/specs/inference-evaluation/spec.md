# Inference evaluation specification

## Purpose

Define the evidence needed to evaluate language model serving on one GPU and explain the trade-offs in model selection and operation.

## Requirements

### Requirement: Serve a chosen language model on one GPU

The service SHALL run a language model selected by the implementer on one NVIDIA L40S with 46 GB of VRAM.

#### Scenario: Serve a chat request

- **WHEN** a single chat user sends a request to the running model on the target GPU
- **THEN** the service returns model-generated output.

### Requirement: Measure capacity across the requested workloads

The evaluation SHALL measure a single chat user and separate agent workloads at 1, 5, 10, and 20 concurrent sessions.

#### Scenario: Establish the chat baseline

- **WHEN** one chat user exercises the service
- **THEN** the measurement files record the observed service behavior for the chat workload.

#### Scenario: Evaluate agent concurrency

- **WHEN** the agent workload is exercised at each requested concurrency level
- **THEN** the measurement files identify the session count and observed outcome for each run, including any level the service cannot sustain. The confirmed Profile B timing targets are p95 time to first generated output ≤ 2.0 seconds and generation speed ≥ 15.0 output tokens/s for every user. Apply both inclusively to unrounded measurements at each tested concurrency. Report the highest qualifying level and its completion, recall and quality evidence.

### Requirement: Evaluate output quality

The evaluation SHALL measure output quality using both the supplied public test sets and the supplied Czech-language test set.

#### Scenario: Run the supplied checks

- **WHEN** the evaluator runs the supplied quality checks against the selected model
- **THEN** the results identify the test set for each quality measurement.

### Requirement: Submit evidence and explain decisions

The submission SHALL include measurement files sufficient for an independent reviewer to recompute the reported results and a short report explaining the model choice, serving decisions, and observed trade-offs.

#### Scenario: Review the evaluation independently

- **WHEN** a reviewer receives the measurement files and report
- **THEN** they can recompute the reported results from the files and trace the trade-offs discussed in the report to the relevant measurements.
