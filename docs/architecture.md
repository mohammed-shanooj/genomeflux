# Architecture

## Components

| Module | Responsibility |
| --- | --- |
| `gitstore.py` | Resolve commit refs, enumerate tracked regular blobs, decode Python sources, obtain an inclusive first-parent path. |
| `static.py` | Parse Python syntax; normalize AST nodes; build qualified-symbol and direct call-site inventory. |
| `interpreter.py` | Evaluate bounded AST operations; classify returned values, modeled exceptions and unsupported behavior. |
| `model.py` | Shared probe/outcome data, defensive value bounds and canonical type-aware encodings. |
| `engine.py` | Validate JSON probes, cache module parse and outcomes, compare evidence, aggregate genomes and construct timelines. |
| `report.py` | Generate machine-readable JSON and review-friendly Markdown from the same report. |
| `cli.py` | Public CLI, resource options, output routing and CI exit semantics. |

## Design invariants

1. Repository snapshots are identified by full immutable commit hashes. Uncommitted edits are irrelevant to a committed-snapshot analysis.
2. Probe identity includes path, function, typed arguments and case ID. Repeated file contents are reused across commit history using Git blob hashes.
3. Structural signals and behavioral observations remain separate. An AST change is not treated as a behavioral regression.
4. Unknown evidence propagates to the comparison and incomplete genomes are never assigned a complete signature.
5. Historical timelines traverse every commit of the selected first-parent range up to the explicit limit. A binary search would assume monotonic failures and could miss restoration or intermittent changes.
6. Reports operate locally; the subject's native code is not invoked. No service endpoints or telemetry are part of the core.

## Extending the engine

A future language adapter should provide a structural inventory and explicit outcome observations with a documented execution model. A runtime adapter must define its trust boundary, resource controls and side-effect policy separately from this restricted interpreter. Avoid silently mixing hashes from incompatible models.

Complexity is approximately linear in parsed source and interpreter work, plus Git tree enumeration and AST indexing. A timeline evaluates at most one case per unique (blob, probe identity) pair within a report. Structural inventory costs are proportional to the scanned files and AST size. No timing/performance guarantees have been established across large repositories.
