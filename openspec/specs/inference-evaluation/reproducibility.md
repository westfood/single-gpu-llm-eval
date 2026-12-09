# Suite execution and evidence

A fresh checkout must list its runnable suites and verify the supplied assignment bundle offline. Suite inputs, model revisions and serving dependency locks belong in source control. The original bundle must match its supplied SHA-256 manifest and retain its attribution.

Provisioning must accept a target SSH host and Git revision, install the chosen suite under the evaluation user, and leave GPU execution as an explicit action. Each run must isolate evidence by suite and run ID. A resumed run must use the same source and reference scores. Each report must regenerate from recorded measurements without a live model. Published historical summaries must identify their corresponding workload.

See the [suite catalog and reproduction commands](../../../test-suites/) and [evaluation outputs](../../../eval-outputs/).
