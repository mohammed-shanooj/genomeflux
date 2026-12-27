# Contributing to GenomeFlux

Thanks for helping build reliable software-history analysis.

1. Look for an existing issue or open one with a small reproducible case.
2. Create a branch and add tests for your change.
3. Run `python -m unittest discover -s tests -v`.
4. Describe what changed, which cases cover it, and any new limitations in the pull request.

The most valuable early contributions are unsupported-semantics reports with synthetic examples, type-aware fingerprint edge cases, Git history fixtures and safety review. Do not add native-code execution paths or weaken the unknown-result semantics without discussing the trust boundary. Prefer small pure functions and deterministic, dependency-free tests.

Use respectful, constructive communication. All contributions to this project are offered under the MIT license.
