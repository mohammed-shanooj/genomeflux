# Supported Python and evidence boundaries

GenomeFlux 0.2.1 models a useful subset of pure synchronous functions. Its AST interpreter evaluates explicit nodes with bounded data. It is not a native CPython runtime, full symbolic executor, or security sandbox.

## Modeled operations

- JSON-like parameters and bounded intermediate `None`, booleans, integers, finite floats, strings, lists, tuples and dictionaries with string keys.
- Top-level synchronous functions, ordinary positional and keyword-only arguments, positional-only arguments and immutable literal defaults.
- Module-level literal bindings and same-module helper calls.
- Local name assignments, numeric augmented assignments, return, if/else and conditional expressions.
- For/while, break/continue and loop else blocks, subject to the shared budget.
- Boolean short circuit, arithmetic + - * / // %, ordered comparisons, membership, indexing and slicing. Identity checks are limited to singleton values.
- Selected builtins: abs, len, min, max, sum, all, any, round and bounded range.

The interpreter does not use arbitrary attribute access, eval, exec, imports, filesystem APIs, application hooks, or bytecode from a subject repository. No mutable operations on container contents or in-place mutation of lists and dictionaries are supported.

## Unknown or unmodeled cases

- Module declarations with executable statements, classes, wildcard imports or rebound global names.
- External calls, imported state, instance methods, many advanced Python constructs, async, closures, decorators, generators, comprehensions, exception handling, explicit raises, and dynamic dispatch.
- Unsupported operations reached during evaluation, unavailable files/functions, decoding or parsing failures, invalid data and resource exhaustion.

Imports and annotations are not executed. Import/annotation effects and module initialization are outside the model. Even imports unused by the modeled function can have effects in native Python. A probe result must therefore be described as observed within GenomeFlux's restricted semantics.

Some unsupported expressions in an unvisited branch may not affect a given probe. A different input may reach that branch and become unknown. Some scope-changing syntax causes a function to be rejected up front.

## Equality and fingerprints

A return is encoded with explicit type tags. Bool, int and float are distinct; floats use hexadecimal representation, including signed zero; list and tuple are distinct; dictionary insertion order is preserved as observable. SHA-256 covers the typed outcome and its status. Modeled exceptions use exception **type only**, excluding messages, stack traces and side effects. Unknown outcomes receive no behavioral fingerprint.

A complete genome hashes the sorted case IDs, all known case fingerprints and the typed input-suite identity. Reordering probes does not change the suite hash. A partial run reports its coverage but no complete genome fingerprint. These are deterministic evidence summaries, not proof of semantic equivalence.

Static hashes are based on AST structure after stripping docstrings; they do not represent observable behavior and do not resolve all bindings, call edges or conditional definitions.

## Source validation

GenomeFlux asks the running Python compiler to validate each parsed module and discards the code object without running it. A compiler error anywhere in a module makes its probes unavailable and comparisons unknown. Static scans list the file under skipped paths. Use a Python version compatible with the source syntax.

## Resource limits

| Item | Limit |
| --- | --- |
| Probe file | 1 MiB, 128 cases |
| Timeline | 200 commits, 10,000 observations |
| Git tree listing | 16 MiB per lookup |
| Static scan | 1,000 Python files |
| Single source blob | 128 KiB |
| AST | 20,000 nodes |
| Evaluator | 10,000 operations per case by default; maximum configurable 100,000 |
| Integer | 256 bits |
| String | 4,096 characters |
| Container/range | 256 items |
| Value graph | 4,096 nodes, 20 levels |
| Function depth | 24 |
| Expression depth | 80 |

Git reads have a 30-second command timeout. These bounds are defensive application limits, not a mathematically verified resource or isolation guarantee. For unfamiliar repositories use an isolated, least-privilege environment with operating system resource limits. Do not run unknown code merely to obtain a probe.
