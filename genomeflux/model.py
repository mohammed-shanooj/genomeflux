"""Shared types and deterministic, type-aware evidence encoding."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Any


class GenomeError(Exception):
    """Invalid user input, repository error, or invalid project data."""


class Unsupported(Exception):
    """Behavior cannot be established by the interpreter."""


class BudgetExceeded(Unsupported):
    """A declared resource boundary was reached."""


MAX_INT_BITS = 256
MAX_TEXT = 4096
MAX_ITEMS = 256
MAX_VALUE_NODES = 4096
MAX_VALUE_DEPTH = 20


def validate_value(value: Any, *, depth: int = 0, counter: list[int] | None = None) -> Any:
    """Restrict all values crossing the evaluator boundary to bounded data."""
    counter = [0] if counter is None else counter
    counter[0] += 1
    if counter[0] > MAX_VALUE_NODES or depth > MAX_VALUE_DEPTH:
        raise BudgetExceeded("value is too deeply nested or contains too many elements")
    kind = type(value)
    if value is None or kind is bool:
        return value
    if kind is int:
        if value.bit_length() > MAX_INT_BITS:
            raise BudgetExceeded("integer exceeds 256 bits")
    elif kind is float:
        if not math.isfinite(value):
            raise Unsupported("non-finite floating point result")
    elif kind is str:
        if len(value) > MAX_TEXT:
            raise BudgetExceeded("string exceeds 4096 characters")
    elif kind in (list, tuple, dict):
        if len(value) > MAX_ITEMS:
            raise BudgetExceeded("container exceeds 256 items")
        if kind is dict:
            for key, item in value.items():
                if type(key) is not str:
                    raise Unsupported("dictionary keys must be strings")
                validate_value(key, depth=depth + 1, counter=counter)
                validate_value(item, depth=depth + 1, counter=counter)
        else:
            for item in value:
                validate_value(item, depth=depth + 1, counter=counter)
    else:
        raise Unsupported(f"unsupported value type: {kind.__name__}")
    return value


def tagged(value: Any) -> Any:
    """A canonical encoding distinguishes booleans, integers, floats and tuples."""
    kind = type(value)
    if value is None:
        return ["null"]
    if kind in (bool, int, str):
        return [kind.__name__, value]
    if kind is float:
        return ["float", value.hex()]
    if kind in (list, tuple):
        return [kind.__name__, [tagged(v) for v in value]]
    if kind is dict:
        return ["dict", [[key, tagged(val)] for key, val in value.items()]]
    raise Unsupported("cannot encode result")


def digest(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Probe:
    id: str
    path: str
    function: str
    args: list[Any] = field(default_factory=list)
    kwargs: dict[str, Any] = field(default_factory=dict)

    def identity(self) -> dict[str, Any]:
        return {"id": self.id, "path": self.path, "function": self.function,
                "args": tagged(self.args), "kwargs": tagged(self.kwargs)}

    def content(self) -> dict[str, Any]:
        return {"id": self.id, "path": self.path, "function": self.function,
                "args": self.args, "kwargs": self.kwargs}


@dataclass(frozen=True)
class Outcome:
    status: str
    signature: Any = None
    value: Any = None
    detail: str = ""

    @property
    def known(self) -> bool:
        return self.status in {"returned", "raised"}

    def as_dict(self) -> dict[str, Any]:
        result = {"status": self.status}
        if self.status == "returned":
            result["value"] = self.value
            result["typed_value"] = self.signature
        elif self.status == "raised":
            result["exception"] = self.signature
        if self.detail:
            result["detail"] = self.detail
        if self.known:
            result["fingerprint"] = digest([self.status, self.signature])
        return result


def relation(before: Outcome, after: Outcome) -> str:
    if not before.known or not after.known:
        return "unknown"
    return ("match" if (before.status, before.signature) == (after.status, after.signature)
            else "changed")
