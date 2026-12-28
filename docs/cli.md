# Command-line reference

Install from the checkout with `python -m pip install -e .` or run commands as `python -m genomeflux` from the checkout.

## scan

```bash
genomeflux scan --repo . --ref HEAD --format json
```

Git commands ignore inherited `GIT_*` variables so the requested repository determines which history is read. Tree listings use temporary disk space. GenomeFlux rejects listings over 16 MiB before loading them into memory. For larger repositories, use `compare --skip-structure` or `timeline` to look up only probe paths.

Enumerates regular tracked `.py` files, up to 1,000 per commit. Each function found at module/class/function body level receives a qualified symbol, source line, normalized AST hash and unordered direct call-site names. Conditional definitions are not exhaustively indexed. Parse failures are reported as skipped files. No behavior inference is made by this command.

## compare

```bash
genomeflux compare old new --repo . --probes cases.json
```

Compares two commit-ish references. It does not require a linear relationship between them. Each case includes input, before/after immutable blob IDs, outcomes and verdict. The structural report shows added, removed and changed AST fingerprints and counts AST matches. Paths with skipped or ambiguous symbols are excluded from structural conclusions. Use `--skip-structure` for probe-only comparisons or larger repositories.

## timeline

```bash
genomeflux timeline v1.0 HEAD --repo . --probes cases.json --max-commits 100
```

Examines the inclusive first-parent path from baseline to target in chronological order. Default limit 50, maximum 200. The baseline must occur on that path. Merge commits are inspected as snapshots; second-parent branch histories are not replayed. For disconnected or divergent history use two-revision comparison.

Each track compares all observations with the baseline and independently compares each with the immediately preceding observation. An observed change is the earliest known mismatch **inside the selected path**, not proof that the commit introduced a real-world bug. The unknown-prefix field marks gaps before that change (or before the end when no change is known). The restoration field identifies the first later known baseline match. Later changes remain visible in the observations.

## Options

| Option | Applies to | Default / meaning |
| --- | --- | --- |
| `--repo PATH` | all | Current directory. Local Git repository, including bare repositories. |
| `--ref REV` | scan | HEAD. |
| `--format json\|markdown\|html` | all | Markdown. JSON for machine integration, HTML for offline evidence exploration. |
| `--output PATH` | all | Standard output. A supplied file is written or replaced. |
| `--probes PATH` | compare/timeline | Required JSON input. Path is relative to your current working directory. |
| `--steps N` | compare/timeline | 10,000 modeled operations per case, range 100–100,000. |
| `--max-commits N` | timeline | 50, range 1–200. |
| `--skip-structure` | compare | Omit repository-wide static scan. |
| `--fail-on-change` | compare/timeline | Report then exit 1 when any known mismatch is present. |
| `--fail-on-unknown` | compare/timeline | Report then exit 3 for incomplete behavioral evidence. |

## Probe file

```json
{
  "probes": [
    {"id": "fee-at-boundary", "path": "app/pricing.py", "function": "fee", "args": [50], "kwargs": {"region": "US"}}
  ]
}
```

Exactly one top-level `probes` array, with 1–128 probes. IDs must be unique. The function must be a synchronous top-level identifier and path must refer to a regular tracked Python file. Supply JSON arrays/objects for arguments. No Python expressions, imports, or executable setup are accepted. JSON input uses finite numeric values, bounded containers and string keys. Use a separate probe file with synthetic input when sharing reports.

## Report schema v1

The `schema` field is `genomeflux-report-v1`. Compare reports contain `baseline`, `target`, `summary`, `cases`, `structure`, `operation_budget`, `probe_suite_fingerprint`, `baseline_genome`, and `target_genome`. The genomes include counts of known and total probes, completeness and a SHA-256 when complete. Timeline reports contain `tracks` (each with observations) plus ordered `genomes`. Output retains probe arguments and results, so review it before publishing. Fingerprints are versioned by domain labels. AST fingerprints depend on the Python parser version; pin the interpreter for reproducible structural hashes.

## Exit status

- **0** — Report completed, or requested gates passed.
- **1** — Known changes observed and `--fail-on-change` supplied.
- **2** — Invalid usage, Git revision, probes, or failed output.
- **3** — Unknown outcomes occurred and `--fail-on-unknown` supplied. Has precedence over exit 1.

Scan may report skipped paths with exit 0; inspect `skipped` when requiring a complete static inventory.

## Offline visual reports

```bash
genomeflux timeline v1 v5 --repo demo-history --probes examples/probes.json \
  --format html --output genomeflux-report.html
```

Open the output locally. Search evidence, filter verdicts, expand detailed outcomes, navigate from the commit matrix to a probe, and use Print / PDF. HTML is self-contained, with no external script, stylesheet, analytics, or network dependency. All original probe inputs and modeled outcomes are visible, so review them before sharing. The public demo is built solely from a synthetic fixture.
