<p align="center">
  <img src="docs/assets/genomeflux-banner.png" alt="GenomeFlux — Trace the behavior of code through time" width="100%">
</p>

# GenomeFlux

**Trace the behavior of code through time.**

GenomeFlux is an experimental, open-source developer CLI for comparing the observable behavior of Python functions across Git revisions. Define reproducible input cases once, fingerprint their results at each commit, and discover when a refactor or feature change altered the behavior those cases exercise.

[Quick start](#quick-start) · [Probe workflow](#workflow) · [CLI reference](docs/cli.md) · [Supported Python](docs/semantics.md) · [Architecture](docs/architecture.md) · [Contribute](CONTRIBUTING.md)

[![Tests](https://github.com/mohammed-shanooj/genomeflux/actions/workflows/ci.yml/badge.svg)](https://github.com/mohammed-shanooj/genomeflux/actions/workflows/ci.yml) [![MIT license](https://img.shields.io/badge/license-MIT-6ee7d2)](LICENSE) [![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776ab)](pyproject.toml) [![Release](https://img.shields.io/github/v/release/mohammed-shanooj/genomeflux?include_prereleases)](https://github.com/mohammed-shanooj/genomeflux/releases)

**v0.2.1 · Alpha · Git · Zero runtime dependencies**

[Explore the interactive demo](https://mohammed-shanooj.github.io/genomeflux/) · [Download releases](https://github.com/mohammed-shanooj/genomeflux/releases)

## Why GenomeFlux?

A source diff shows what was edited. A behavioral probe can show what that edit does to a particular input. GenomeFlux binds those observations to immutable Git commits and keeps the evidence together in a reproducible report.

Use it to:

- **Review refactors.** Run the same cases before and after a rewrite to find observable differences, alongside structural changes.
- **Investigate regressions.** Trace a boundary input through historical commits and identify the earliest observed departure from the baseline, including later restorations.
- **Review AI-generated changes.** Preserve explicit examples of intended behavior and report where generated code differs.
- **Gate pull requests.** Emit JSON for automation, Markdown for humans, and nonzero exit codes on observed differences or gaps in evidence.
- **Investigate visually.** Generate a self-contained HTML dashboard with a commit-by-probe matrix, searchable evidence, fingerprints, and printer-friendly output. No server is required.

## An example: a one-character regression

A shipping rule originally grants free shipping on orders of 50 or more. A refactor preserves the tested behavior, but a later edit changes `>=` to `>`. The code still looks plausible; the boundary case now costs 5.

| Revision | Code evolution | Probe: shipping_cost(50) | Compared with v1 |
| --- | --- | --- | --- |
| v1 | Original rule | `0` | Baseline |
| v2 | Equivalent refactor for this input | `0` | Match |
| v3 | Strict greater-than comparison | `5` | Changed |
| v4 | External policy lookup | Unknown | Unknown |
| v5 | Rule restored | `0` | Match |

The included demo creates all five commits locally. GenomeFlux detects v3 as the first observed change and v5 as the first observed restoration. The gap at v4 is deliberately marked unknown. No risk score or equivalence claim is invented.

## Quick start

Requirements: Python 3.10 or newer, and Git with a local clone containing the revisions to analyze.

```bash
git clone https://github.com/mohammed-shanooj/genomeflux.git
cd genomeflux
python -m venv .venv
# Activate the environment (Linux / macOS):
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e .
genomeflux --version
```

Already have Python and Git? From the checkout, `python -m genomeflux --help` works without installing anything. No AI API key, account, service, or runtime dependency is required. GenomeFlux is not yet published to PyPI.

Run the self-contained demo from this repository root:

```bash
python examples/make_history.py demo-history
genomeflux compare v1 v3 --repo demo-history --probes examples/probes.json
genomeflux timeline v1 v5 --repo demo-history --probes examples/probes.json
# Generate the interactive, offline dashboard:
genomeflux timeline v1 v5 --repo demo-history --probes examples/probes.json \
  --format html --output genomeflux-report.html
```

Open the generated HTML report in a browser. The [public demo](https://mohammed-shanooj.github.io/genomeflux/) is generated from the same fixture, not a mockup.

The demo requires a new directory named `demo-history`. It creates a separate Git repository and never changes the GenomeFlux checkout.

<details>
<summary>Example comparison output</summary>

```text
match: 2 · changed: 1 · unknown: 0

Probe                    Baseline         Target           Verdict
free-shipping-boundary   return 0         return 5         changed
paid-shipping            return 5         return 5         match
discount-eligibility     return true      return true      match
```

This is a compact rendering of the actual demo results. The full Markdown report includes commit IDs, the structural delta and both suite fingerprints.

</details>

## Workflow

Create a local probe file for the Python functions you want to track. The path is relative to the root of the repository being examined, and the function is a top-level Python function name.

```json
{
  "probes": [
    {
      "id": "boundary-50",
      "path": "pricing.py",
      "function": "shipping_cost",
      "args": [50]
    },
    {
      "id": "paid-shipping",
      "path": "pricing.py",
      "function": "shipping_cost",
      "args": [49]
    }
  ]
}
```

Run `scan` first to see available functions and their structural fingerprints. Then compare a base commit and the candidate revision using the same probe file.

```bash
genomeflux scan --repo /path/to/project --ref HEAD
genomeflux compare HEAD~1 HEAD --repo /path/to/project --probes probes.json
genomeflux timeline v1.0 HEAD --repo /path/to/project --probes probes.json \
  --format json --output genomeflux-report.json
```

The CLI reads regular tracked Python blobs directly from Git objects. It does not checkout old commits, change the worktree, install historical dependencies, or import subject modules as executable Python.

### Interpreting the verdicts

| Verdict | Meaning |
| --- | --- |
| **match** | For this exact input, both modeled observations returned the same type-aware value or raised the same modeled exception type. |
| **changed** | The observed outputs, types, or modeled exception types differ. The supplied input is concrete evidence of the difference within the model. |
| **unknown** | At least one observation was missing, unsupported, unavailable, or over budget. There is insufficient evidence to compare. |

A changed observation can be intentional. The tool does not decide whether a change is a bug. A match proves no more than agreement on the supplied probes in the supported subset.

## How it works

```mermaid
flowchart LR
    G["Git commit + tracked blobs"] --> P["Python AST parser"]
    P --> S["Structural inventory"]
    P --> I["Bounded pure-function interpreter"]
    Q["JSON input probes"] --> I
    I --> O["Typed outcomes + SHA-256"]
    S --> R["Evidence report"]
    O --> R
    R --> T["Compare / first-parent timeline"]
```

- **Behavioral genome:** Deterministic fingerprints of known typed outcomes. The complete suite receives a fingerprint only when every case is known. Unknowns cannot be hidden inside a match.
- **History engine:** Reads immutable Git snapshots along an explicitly bounded first-parent path. Caches observations by blob and probe identity.
- **Structural inventory:** Normalized AST fingerprints (ignoring comments, formatting and docstrings) and direct call-site names. Structural equality and observed behavioral agreement are distinct.
- **Mutation timeline:** Tracks baseline-relative differences, adjacent observations, first observed changes, first observed restorations and uncertainty.
- **Evidence renderer:** JSON, Markdown and offline HTML reports, with exact commits, probe arguments, observed results and reasons for unknowns.

## CI integration

For a trusted, maintained probe suite, add a step in your existing workflow after fetching complete Git history and installing GenomeFlux from a pinned revision:

```bash
genomeflux compare "$BASE_SHA" "$HEAD_SHA" --probes probes.json \
  --skip-structure --fail-on-change --fail-on-unknown \
  --format json --output genomeflux-report.json
```

Exit codes: `0` completed; `1` observed change when requested; `2` input/repository error; `3` unknown evidence when requested (takes precedence over change). See [CI integration](docs/ci.md) for configuration guidance.

## Scope and roadmap

This is a working **alpha**, intentionally restricted to predictable, bounded Python use cases. The interpreter models a subset of Python functions using the AST, not native execution. It cannot certify general semantic equivalence, reproduce arbitrary application environments, simulate I/O, or prove the absence of regressions.

| Delivered in v0.2 | Proposed, not implemented |
| --- | --- |
| Python structural inventory | More languages |
| JSON probes and typed outcomes | Generated differential probes |
| Pure-function interpreter | Optional isolated runtime adapters |
| Git revision comparison and timelines | Rich inter-module call graph |
| JSON/Markdown/HTML reports and CI exits | IDE extension and interactive repository integration |

Read [supported semantics](docs/semantics.md) and [security notes](SECURITY.md) before using the tool on unfamiliar repositories.

## Development

```bash
python -m unittest discover -s tests -v
```

The public demo can be regenerated using `python examples/build_demo.py`.

Tests use disposable, synthetic Git repositories and trusted differential examples. Contributions, edge cases and reproducible bug reports are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [community code of conduct](CODE_OF_CONDUCT.md).

## License

Released under the [MIT License](LICENSE).

Maintained under **Manifest Studios LTZ**. GenomeFlux is an independent implementation of established ideas in differential testing, static analysis and Git history investigation; it does not claim to have invented those fields.
