# Changelog

## 0.2.1

- Report compiler-invalid modules as unavailable for probes and skipped in static scans.
- Ignore inherited Git repository overrides in analysis and demo creation.
- Limit tree listing memory, keep one tree at a time, reduce source and AST caches, and restrict behavioral lookups to probe paths.
- Add regression tests and update the CLI and semantics guides.

## 0.2.0

- Self-contained offline HTML reports for scan, compare and timeline.
- Visual commit-by-probe matrix, searchable and filterable evidence, printable layout, and escaped untrusted values.
- Reproducible public demo, improved repository branding and contribution templates.
- Automated HTML report and injection escaping tests, with demo build verification in CI.

The report-v1 JSON schema and CLI exit codes remain unchanged. The restricted Python behavior model is still alpha.

## 0.1.0

Initial alpha release.

- Git-object-based Python inventory and structural AST fingerprints.
- Local, bounded, pure-function interpreter with explicit unknown outcomes.
- JSON probes, individual type-aware SHA-256 outcomes, and complete-suite genome hashes.
- Two-revision comparison, structural deltas and first-parent behavioral timeline.
- Reports in JSON and Markdown with CI gate exit codes.
- Reproducible five-commit demonstration, documentation and automated regression/differential tests.

Runtime replay of arbitrary Python applications, symbolic equivalence proofs, multi-language analysis, package-registry publishing and IDE integrations are outside this release.
