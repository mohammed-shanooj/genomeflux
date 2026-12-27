# Using GenomeFlux in CI

Pin the GenomeFlux source revision, use a Git checkout that includes both the reviewed base and candidate commits, and keep the probe suite trusted. The tool is a supplemental check alongside your existing application tests.

Example step sequence for a workflow running on a repository you own:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- name: Install GenomeFlux
  run: python -m pip install "git+https://github.com/mohammed-shanooj/genomeflux.git@<reviewed-commit-sha>"
- name: Compare known-good and candidate behavior
  env:
    BASE_SHA: ${{ github.event.pull_request.base.sha }}
    HEAD_SHA: ${{ github.event.pull_request.head.sha }}
  run: |
    genomeflux compare "$BASE_SHA" "$HEAD_SHA" \
      --probes probes.json --skip-structure --fail-on-change --fail-on-unknown \
      --format json --output genomeflux-report.json
```

Replace the placeholder with the full SHA you have reviewed. Use this fragment inside a `pull_request` workflow; different event types need their own base and target. For production CI pin action versions to reviewed SHAs and use read-only permissions. Keep workflows for untrusted pull requests isolated from deployment credentials. Run gates without `--fail-on-unknown` only if your team explicitly accepts partial evidence. Unknown results never imply a pass in the report itself.

Probes and outputs may contain input values. Avoid secrets, customer data, or proprietary values in publicly uploaded artifacts and pull request comments. No automatically posted comments are enabled by the tool.
