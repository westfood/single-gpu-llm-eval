## MODIFIED Requirements

### Requirement: Serve a chosen language model on one GPU

The service SHALL run an open-weights model locally on one NVIDIA L40S with 46 GB of VRAM. It SHALL expose OpenAI-compatible chat completions with streaming, usage reporting and tool calling. Install software in the assigned user account on Ubuntu without root or Docker. Use only supplied test inputs and local inference.

#### Scenario: Serve a chat request

- **WHEN** a single chat user sends a request to `POST /v1/chat/completions` on the local endpoint
- **THEN** the service returns model-generated output.

#### Scenario: Exercise the supplied example

- **WHEN** the client submits the sample request and returns the tool result in a tool-role message
- **THEN** it verifies the tool name and argument, followed by a valid final JSON object with the three fields and status specified by the example. Send only API fields, request streamed usage and retain the supplied output limit of 400 tokens.

#### Scenario: Account for GPU memory

- **WHEN** the model and quantization are selected
- **THEN** document the launch settings, explain one rejected alternative, and calculate the memory required for weights, concurrent KV caches at the target context length, runtime overhead and headroom.
- **AND** compare the budget with an observed `nvidia-smi` measurement and explain the difference. Record the model revision, tokenizer, weight and cache precision, runtime version and launch parameters so the calculation can be reproduced.

### Requirement: Measure capacity across the requested workloads

The evaluator SHALL build a load generator and record median and p95 time to first token, generation speed per user, aggregate throughput, GPU and KV-cache utilization, and rejected or prematurely terminated requests.

#### Scenario: Establish the chat baseline

- **WHEN** one user sends short Czech chat prompts with inputs and responses on the order of hundreds of tokens
- **THEN** report the single-user measurements separately from agent traffic.

#### Scenario: Evaluate agent concurrency

- **WHEN** the generator drives 1, 5, 10 and 20 concurrent sessions using the supplied scenario generator
- **THEN** each session uses the shared prefix, retains its history across six steps, and grows toward 16,000 tokens or more.
- **AND** check recall at step six of the value introduced at step two. Record actual input token counts from the server at each step. Describe how latency, generation speed and completion change with context length and concurrency, and give the limits of the tested range. A context cap that rejects or truncates the workload must be visible in the results.

#### Scenario: Determine sustainable concurrency

- **WHEN** comparing the baseline with at least three changes selected from context limit, simultaneous sequences, GPU memory allocation, prefix caching, chunked prefill, 8-bit KV cache and weight quantization
- **THEN** tabulate the speed and quality effects of each change. The confirmed Profile B timing targets are p95 time to first generated output ≤ 2.0 seconds and generation speed ≥ 15.0 output tokens/s for every user. Apply both inclusively to unrounded measurements at each tested concurrency. Report M as the largest tested concurrency meeting both targets with the required workload, recall and quality checks. Count responses ending at the output cap and report capacity with uncapped completion as a separate result. Report its observed latency and per-user speed alongside completion and quality.
- **AND** identify the measured bottleneck, explain what reaching 20 would require if necessary, and outline a design for 100 users covering additional GPUs, model partitioning, separate prefill and generation, queues and priorities.

### Requirement: Evaluate output quality

The evaluator SHALL run the complete, unmodified offline scorer and datasets against the local API with fixed prompt order, temperature 0 and seed 42. The supplied offline dependencies target Linux and Python 3.13.

#### Scenario: Run the supplied checks

- **WHEN** the first working deployment is evaluated at one user before tuning
- **THEN** run the full suite three times with scorer concurrency set to one and retain each result. Report scores for GSM8K (100), IFEval (100), BFCL (50), long-context retrieval (20) and Czech (50), and their unweighted mean.

#### Scenario: Evaluate a trade-off

- **WHEN** a setting changes, and once while all 20 agent sessions are running
- **THEN** repeat the full evaluation with the same inputs and sampling settings. Preserve evidence that the full scorer run overlapped the 20-session workload, including the actual active and failed session counts over time. Retain the output JSON, parameters and errors. Count failed requests as failures.
- **AND** reject a change if the mean drops by more than four percentage points or any suite drops by more than ten percentage points against baseline. Explain the failure and propose an alternative.

### Requirement: Submit evidence and explain decisions

The submission SHALL provide reproducible code and measurement evidence in a single archive for email delivery. The report SHALL fit within three pages.

#### Scenario: Review the evaluation independently

- **WHEN** the reviewer opens the submission
- **THEN** the README explains how to reproduce the runs using the configuration, load generator, measurement scripts and scenarios. Include raw measurements, all full-run quality result JSON files, and versions and licenses for models and libraries.
- **AND** the report explains the VRAM budget, workload and tuning results, capacity verdict, limitations and next steps. Keep secrets out of deliverables.

#### Scenario: Hand over and defend the results

- **WHEN** preparing the delivery
- **THEN** package the reproducible source snapshot, scenarios, raw measurements, full scorer outputs and report together. Check that the README works from the packaged snapshot and that the tables can be recomputed.
- **AND** prepare a five-minute presentation for the 20-minute review. Ground the choices, rejected alternatives and limitations in the measurements.

## ADDED Requirements

### Requirement: Optional service security

If the bonus is undertaken, the service SHALL enforce access and per-user resource limits through a gateway or reverse proxy. Report its coverage and limitations, including what happens when untrusted text enters a prompt.

#### Scenario: Multiple users share the service

- **WHEN** one authenticated user attempts to consume the available capacity
- **THEN** measure that limits on concurrency, request rate, input size and generated tokens preserve capacity for another user. Restrict listening interfaces and document per-user key storage and rotation.

#### Scenario: Review the supplied defensive checks

- **WHEN** evaluating the optional gateway with the supplied security fixtures
- **THEN** record outcomes for at least two complementary protections, whether the synthetic secret stayed confidential, and residual risks. Include the gateway and its configuration in the hand-in.
- **AND** describe secret-store references and operational logging that supports investigation while omitting sensitive prompt content, key values and the test secret.
