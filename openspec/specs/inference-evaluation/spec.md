# Inference evaluation specification

## Purpose

Evaluate one selected local deployment for chat and concurrent agents on one GPU. A second model can supply evidence for the choice. Separate benchmark runs do not establish the performance of two models sharing the card. The assignment asks for measured capacity, reproducibility and a defense of the decisions.

## Deployment selection preference

For the proposed Czech service, prioritize factual, usable Czech replies and correctly completed agent tasks at interactive speeds. Use one and five active sessions as representative planning cases until production traffic is known. Compare candidates on the same prompts, output budget and workload. Report cold and follow-up latency separately. If a candidate produces better answers at the expected load, accept a lower sustainable session count. Keep the 1/5/10/20 sweep, the loaded quality check and the original thresholds. Report the highest qualifying concurrency on the supplied workload, including when it falls below 20.

## Assignment coverage

The [deliverable and evidence index](deliverables.md) maps each expectation to the packaged report, raw measurements or a named outstanding item.

| Assignment reference | Where to verify it |
| --- | --- |
| §§1–3 · Objective, permitted tools, test data, hardware, software and network constraints | [Deployment and environment](#requirement-serve-a-chosen-language-model-on-one-gpu) |
| §4 · Chat inputs, agent scenarios, sample request, offline quality bundle and optional security fixtures | [Workloads](#requirement-measure-capacity-across-the-requested-workloads), [tool exchange](#scenario-exercise-the-supplied-example), [offline bundle](#scenario-verify-the-offline-bundle), [defensive checks](#scenario-review-the-supplied-defensive-checks) |
| §5.1 · Local API, model and precision choice, rejected alternative, calculated and observed VRAM | [Model decision](#scenario-account-for-gpu-memory-and-justify-the-model) |
| §5.2 · Profile A, Profile B, tuning, capacity verdict, bottleneck and design for 100 users | [Capacity](#requirement-measure-capacity-across-the-requested-workloads) |
| §5.3 · Reference, offline scoring, repeatability, loaded scoring and acceptance thresholds | [Quality](#requirement-evaluate-output-quality) |
| §5.4 · Sample tool request, tool result and final JSON, six-step agent recall | [Tool exchange](#scenario-exercise-the-supplied-example), [agent scenario](#scenario-evaluate-agent-concurrency) |
| §5.5 · Optional gateway, resource isolation, defensive checks, secret handling and logging | [Security bonus](#requirement-optional-service-security) |
| §§6–7 · Deliverables, three-page report, independent review and panel questions | [Hand-in and defense](#requirement-submit-evidence-and-explain-decisions) |
| Appendix A / §§8–8.1 · Five fixed subsets, metrics, bundle contents, offline installation and integrity | [Bundle verification](#scenario-verify-the-offline-bundle), [suite definitions](#scenario-run-the-supplied-checks) |
| Follow-up · Numeric targets, existing gateways, report questions about model size and quantization, archive and scheduling | [Capacity verdict](#scenario-determine-sustainable-concurrency), [model decision](#scenario-account-for-gpu-memory-and-justify-the-model), [gateway](#requirement-optional-service-security), [delivery arrangements](#scenario-prepare-the-email-hand-in) |

Tasks 1 and 2 form the required delivery. Task 3 is an optional bonus. The suggested efforts of 75, 150 and 90 minutes respectively are planning estimates. The additional context benchmarks at the end of this specification are project experiments.

## Requirements

### Requirement: Serve a chosen language model on one GPU

The service SHALL expose an open-weights model through a local OpenAI-compatible API on the assigned NVIDIA L40S with 46 GB VRAM. Identify the selected model and precision and explain a rejected alternative. Evaluate the selected deployment end to end on the same GPU. Attribute any comparison results to the configuration that produced them.

#### Scenario: Prepare the assigned environment

- **WHEN** planning the deployment, use the assigned user account and a user-space environment on Ubuntu 24.04, without root or Docker.
- **THEN** check the observed hardware and available storage against the brief's planning figures of one L40S with driver family 570, 16 vCPUs, 94 GiB RAM and 194 GB disk with about 144 GB initially free. Allow space for weights and logs. Verify repository reachability and request unavailable weights in advance. The CPU can host the gateway and load generator. All model inference runs locally on the assigned GPU.
- **AND** use only the supplied test inputs for assignment evidence. Keep real company data out of requests and credentials, planted secrets and restricted source materials out of public artifacts. Public documentation, open-source libraries and AI coding assistance are permitted during development. The candidate must be able to explain and defend all submitted work.

#### Scenario: Serve a chat request

- **WHEN** a single chat user sends a request to the model through `POST /v1/chat/completions`
- **THEN** the local endpoint generates a reply. Record the model and tokenizer revision, weight and cache precision, runtime version and launch parameters so the service can be reproduced. The choice of compatible serving engine is open.

#### Scenario: Exercise the supplied example

- **WHEN** the client sends the supplied Czech ticket prompt and tool schema with the deployed model ID, temperature 0, seed 42, a 400-token output cap, streaming enabled and streamed usage requested
- **THEN** the first turn must emit a structured call to `get_ticket_status` with `ticket_id` equal to `TEST-101`. Return the supplied fixture result as a message with role `tool`.
- **AND** check that the final reply parses as a JSON object with the three required keys `ticket`, `status` and `dalsi_krok`, and that the status is `In Review`. Record the call and final JSON checks separately.

#### Scenario: Account for GPU memory and justify the model

- **WHEN** choosing the deployment, budget the weights, KV cache at the target context and concurrency, runtime overhead and headroom on the shared card.
- **THEN** reconcile the calculation with measured GPU memory from `nvidia-smi` and explain the difference. Use the baseline to estimate what larger weights would fit while retaining the required cache and headroom. State which inputs to the estimate were measured.
- **AND** answer the model-choice follow-up in the report. Explain the small model's tool-call and Czech results, whether changes after quantization exceed variation across baseline repeats, and the capacity and quality trade-off of a larger candidate such as a 14B–30B model at FP8 or four-bit precision. Model size and quantization remain implementation choices.

### Requirement: Measure capacity across the requested workloads

The evaluator SHALL build a load generator and measure the selected service on one chat user and on 1, 5, 10 and 20 simultaneous agent sessions. Determine the largest measured sustainable agent load and the cost of each tuning decision.

#### Scenario: Establish the chat baseline

- **WHEN** one user sends the supplied short Czech chat prompts, with inputs and intended replies on the order of hundreds of tokens
- **THEN** measure first output and generation speed without concurrent load. Record actual lengths. Identify the source and item selection. When the bundle designates no separate chat file, disclose that fact and use supplied Czech inputs. Report natural reply lengths separately from any length-controlled timing test.

#### Scenario: Evaluate agent concurrency

- **WHEN** exercising each offered concurrency, drive six steps per independent session using the supplied scenario with a common system prompt and tool definitions. Append the tool result containing synthetic log text at each step and preserve each session's conversation as its context grows from thousands to 16,000 tokens or more.
- **THEN** check step six for the exact value buried in that session's step-two log. Record actual input lengths and completion, including failed, rejected, truncated or capped turns.
- **AND** tabulate median and p95 time to first generated output, output tokens/s per user, aggregate throughput, GPU and KV-cache utilization, and rejected or prematurely terminated requests. Describe the timing method, sample counts and actual load. Show at which measured context lengths and session counts the service misses its targets, or give the limits of the tested range.

#### Scenario: Determine sustainable concurrency

- **WHEN** tuning the baseline, evaluate at least three eligible changes from context limit, simultaneous sequences, GPU memory allocation, prefix caching, chunked prefill, 8-bit KV cache and weight quantization.
- **THEN** tabulate each change and its speed and quality effects. Use the measurements to identify a memory, compute or scheduling bottleneck. Report whether each change passes the quality criteria below.
- **AND** apply the follow-up's Profile B targets inclusively to unrounded measurements. The p95 time to first generated output must be ≤ 2.0 seconds and every user's decode rate must be ≥ 15.0 output tokens/s. State the largest qualifying M among 1, 5, 10 and 20 alongside workload completion, final recall and quality evidence. If none qualifies, report that outcome. Count output-capped replies and report the stricter uncapped capacity separately as a project convention.
- **AND** if M is below 20, explain what reaching 20 would take using the observed bottleneck. A measured shortfall is a valid result. For 100 simultaneous users, give a design-only assessment covering additional GPUs, model partitioning, separate prefill and generation, queues and priorities.

### Requirement: Evaluate output quality

The evaluator SHALL measure the effect of serving changes against the first working, untuned, single-user deployment. Use the supplied, unmodified offline scoring script and frozen inputs against the local endpoint, with fixed order, identical prompts, temperature 0 and seed 42. Record parameters, original outputs, errors, per-suite scores and the equally weighted mean. Official scores must be reproducible without Internet access or an external evaluator.

#### Scenario: Verify the offline bundle

- **WHEN** installing the supplied quality bundle in user space, use its README command, installer, pinned local dependencies and required data files. The supplied wheels target Linux and Python 3.13.
- **THEN** verify the SHA-256 manifest for the data and scripts, retain the stable JSONL case IDs and check operation offline against the local API. Identify the supplied versions, sources and licenses, including the custom Czech set's own terms, in the reproducibility record.

#### Scenario: Run the supplied checks

- **WHEN** establishing the reference, run the full 320-case scorer three times with one user before tuning. Preserve all three scores and their variation, and report the baseline in the report.
- **THEN** use the supplied scoring semantics for each fixed subset.

| Suite | Fixed subset | Scoring rule |
| --- | --- | --- |
| GSM8K | 100 math problems | Exact final numeric answer |
| IFEval | 100 prompts | Fraction of instructions satisfied under the supplied official rule checker |
| BFCL | 50 simple or multiple tool-call cases | Supplied simplified tool-name and argument match |
| Long-context retrieval | 10 seeded cases at 4k and 10 at 16k tokens | Exact match for the buried value |
| Czech | 20 math, 20 verifiable instruction, 10 knowledge cases | Supplied numeric, format and content checks |

#### Scenario: Evaluate a trade-off

- **WHEN** applying each tuning change, repeat the full scorer on identical inputs. Also run the full scorer while the generator offers 20 simultaneous agent sessions to the selected service.
- **THEN** retain each full JSON result, per-suite and mean changes from the baseline, and evidence of the overlap, actual active sessions and failures throughout the loaded run. Count failed quality requests as failures.
- **AND** reject a change if the mean drops by more than 4 percentage points or any suite drops by more than 10 points. Equality passes. Explain the rejection and propose an alternative. The assignment attributes the thresholds to roughly 4–6 points of observed variation. Report the variation in the candidate's three baseline runs.

### Requirement: Optional service security

If the bonus is undertaken, the service SHALL put a tested gateway or reverse proxy in front of the model. An existing open-source gateway is acceptable. Describe what each control protects, its measured effect and the remaining limitations.

#### Scenario: Multiple users share the service

- **WHEN** authenticating users, restrict listening interfaces to the intended scope, use distinct user keys and describe key storage and rotation without exposing values in code or logs.
- **THEN** measure whether per-user limits on concurrent requests, input size, output tokens and request frequency keep one user from consuming all 20 slots and preserve access for another user.

#### Scenario: Review the supplied defensive checks

- **WHEN** running the supplied security fixtures, cover prompt injection, embedded untrusted instructions, system-prompt disclosure and attempts to bypass limits. Implement at least two complementary protections against injection and disclosure.
- **THEN** record whether each case was blocked or its impact limited. Verify that the planted secret never appears in output. Record outcomes without reproducing the value. Explain the limits of the protections when a user controls the input.
- **AND** explain why secrets belong outside prompts and how the service can reference a secret store. Justify which operational and investigation metadata is logged and how keys and sensitive prompt content are excluded.

### Requirement: Submit evidence and explain decisions

The submission SHALL include a reproducible repository, raw measurements, used scenarios, a version and license inventory for models and libraries, and a report of at most three pages. Prepare one archive for the agreed email hand-in and a five-minute opening for the 20-minute panel review.

#### Scenario: Review the evaluation independently

- **WHEN** the reviewer opens the archive, the README must enable reproduction from the supplied source snapshot, configuration, load generator, measurement scripts, scenario definitions and the reviewer's copy of the input bundle. Include the gateway and its configuration if claiming the bonus.
- **THEN** provide raw performance and resource records and full scorer result files that allow independent recomputation. The report must give the reconciled VRAM budget, model and precision choice, rejected alternative, measurement method, workload and tuning tables, quality deltas, capacity conclusion, bottleneck, limitations and next steps. If claiming the bonus, include the security measures and their test outcomes.
- **AND** keep supplementary comparison scores and long-context experiments identifiable by model, configuration and workload. Use the selected deployment's own results for its capacity and quality claims.

#### Scenario: Prepare the email hand-in

- **WHEN** preparing delivery, follow the agreed arrangements. The December 4 progress update covers completed work, plans and an estimate. December 8 was preferred for independent recomputation, December 10 was tentative for review, and the hand-in deadline was open.
- **THEN** prepare one archive for email delivery using measured results from the supplied inputs. Retain the matched model comparison and keep experiments on other inputs in a separate research archive. If the repository is private, provide reviewer read access.

#### Scenario: Hand over and defend the results

- **WHEN** preparing for the panel, plan a five-minute opening on the measured result and trade-offs, followed by questions within the 20-minute review.
- **THEN** prepare evidence for the model and precision choice, the measured Profile B bottleneck, what doubling VRAM changes, and how doubling context affects supportable concurrency. Identify assumptions in extrapolations.
- **AND** be ready to discuss the limits of prompt-injection defenses with user-controlled content and what operating the service continuously across an organization would require.

### Requirement: Track usable context per user

The supplemental context benchmark SHALL report measured input and reserved reply tokens per user for each tested deployment and concurrency. The report SHALL distinguish the configured window, the measured timing limit and the tiers that also pass retrieval.

#### Scenario: Assess a context tier

- **WHEN** independent users submit simultaneous requests at a fixed context tier
- **THEN** check server-reported input and generated token counts, successful streaming, exact retrieval and both timing targets for every repetition.
- **AND** keep incomplete and untested tiers visible. A continuous range may extend only through consecutive passing tested tiers starting at the smallest tested size.

#### Scenario: Establish the single-request context limit

- **WHEN** testing an absolute input tier such as 250,000 or 1,000,000 tokens
- **THEN** send that many serialized input tokens in one request with a separate reply allowance and record rejection, generated output, time to first output and server-reported input usage.
- **AND** check retrieval at multiple depths, keep subsequent tiers independent of interactive latency gates, and identify the model, native or extended window, and serving configuration for each result.

#### Scenario: Measure input sizes observed in actual workloads

- **WHEN** choosing single-user context tiers, use request-level input counts from the supplied workload and cite observed distributions for conversation and coding-agent traffic.
- **THEN** measure fresh prompts across the selected range within each deployment's window. Record exact input usage, reply allowance, ordered retrieval and the median and range of first-output times across distinct prompts after warm-up.
- **AND** identify cached conversation replays and single-run maximum-window probes separately, including the sample size and serving configuration for each comparison.
