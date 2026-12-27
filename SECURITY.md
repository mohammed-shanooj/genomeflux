# Security

GenomeFlux is alpha software. The core does not import, execute, or install the target repository's native code. It reads Git objects and interprets a bounded subset of Python AST nodes. This is a restricted analysis model, not a certified sandbox or a substitute for OS isolation.

- Use a local clone from a trusted source. Treat maliciously constructed Git data and source text as potentially hostile inputs. Run inspection of unfamiliar repositories under least-privilege OS isolation and resource limits.
- Keep Python and Git updated. GenomeFlux invokes the installed Git executable; its security depends in part on the local environment.
- Do not include sensitive data in probe files. Reports include arguments and values and may be published by your workflow. HTML reports escape repository-derived text and use a restrictive Content Security Policy; review generated reports before sharing.
- Do not enable arbitrary runtime execution or reuse privileged workflow credentials for untrusted repositories.

If you find a vulnerability, use GitHub's private vulnerability reporting feature if available. Otherwise open a public issue asking the maintainer to establish a private reporting channel; do not publish exploit payloads, sensitive files or credentials. Include the affected version and a minimal synthetic reproduction when reporting privately.

Only the latest published alpha version is currently maintained. No security audit or formal verification of the interpreter has been completed.
