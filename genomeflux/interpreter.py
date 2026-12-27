"""A deliberately small Python interpreter over AST nodes and bounded data.

Repository code is never imported, compiled to executable bytecode, or passed
to eval/exec. Unsupported syntax and exhausted budgets produce unknowns.
This is a model of pure functions, not a general-purpose Python sandbox.
"""

from __future__ import annotations

import ast
import inspect
import operator
from typing import Any

from .model import (
    BudgetExceeded, MAX_ITEMS, MAX_TEXT, Outcome, Unsupported, tagged,
    validate_value,
)

BINARY = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}
COMPARISONS = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
    ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
    ast.Is: operator.is_, ast.IsNot: operator.is_not,
}
BUILTINS = {
    "abs": abs, "len": len, "min": min, "max": max, "sum": sum,
    "all": all, "any": any, "round": round, "range": range,
}
# Errors produced by explicitly modeled primitives, not evaluator bugs.
MODELED_ERRORS = (ZeroDivisionError, TypeError, ValueError, IndexError,
                  KeyError, OverflowError, UnboundLocalError)


class _Return(Exception):
    def __init__(self, value: Any):
        self.value = value


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


def _literal(node: ast.AST) -> Any:
    if not isinstance(node, (ast.Constant, ast.Tuple, ast.List, ast.Dict, ast.UnaryOp)):
        raise Unsupported("only literal module values and defaults are modeled")
    if any(isinstance(n, (ast.Call, ast.Name, ast.Attribute, ast.Starred)) for n in ast.walk(node)):
        raise Unsupported("non-literal expression")
    try:
        return validate_value(ast.literal_eval(node))
    except (ValueError, SyntaxError, TypeError, RecursionError) as exc:
        raise Unsupported("unsupported literal") from exc


def _immutable(value: Any) -> bool:
    return type(value) not in (list, dict) and (
        type(value) is not tuple or all(_immutable(x) for x in value)
    )


class Module:
    def __init__(self, tree: ast.Module):
        if sum(1 for _ in ast.walk(tree)) > 20000:
            raise BudgetExceeded("module AST exceeds 20,000 nodes")
        self.functions: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
        self.constants: dict[str, Any] = {}
        self.imports: set[str] = set()
        self.bound: set[str] = set()
        for stmt in tree.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._bind(stmt.name)
                self.functions[stmt.name] = stmt
            elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
                for alias in stmt.names:
                    if alias.name == "*":
                        raise Unsupported("wildcard imports may alter module name resolution")
                    name = alias.asname or alias.name.split(".")[0]
                    # __future__ imports are compile directives, not bindings.
                    if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
                        continue
                    self._bind(name)
                    self.imports.add(name)
            elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                if stmt.value is None:
                    continue
                val = _literal(stmt.value)
                for target in targets:
                    if not isinstance(target, ast.Name):
                        raise Unsupported("module assignments must bind simple names")
                    self._bind(target.id)
                    self.constants[target.id] = val
            elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                continue
            elif isinstance(stmt, ast.Pass):
                continue
            else:
                raise Unsupported(f"module-level {type(stmt).__name__} is not modeled")

    def _bind(self, name: str) -> None:
        if name in self.bound:
            raise Unsupported(f"module name is rebound: {name}")
        self.bound.add(name)


class Interpreter:
    def __init__(self, module: Module, steps: int = 10000):
        self.module = module
        self.steps = steps
        self.depth = 0
        self.expression_depth = 0
        self.local_names: list[set[str]] = []

    def tick(self) -> None:
        self.steps -= 1
        if self.steps < 0:
            raise BudgetExceeded("operation budget exhausted")

    def call(self, name: str, args: list[Any], kwargs: dict[str, Any]) -> Any:
        self.tick()
        if self.depth >= 24:
            raise BudgetExceeded("function call depth exceeds 24")
        fn = self.module.functions.get(name)
        if not isinstance(fn, ast.FunctionDef):
            raise Unsupported(f"not a supported synchronous function: {name}")
        if fn.decorator_list or fn.args.vararg or fn.args.kwarg:
            raise Unsupported("decorators, *args and **kwargs are not modeled")
        body_nodes = [n for stmt in fn.body for n in ast.walk(stmt)]
        forbidden = (ast.Global, ast.Nonlocal, ast.FunctionDef, ast.AsyncFunctionDef,
                     ast.ClassDef, ast.Yield, ast.YieldFrom, ast.Lambda,
                     ast.NamedExpr, ast.ListComp, ast.DictComp, ast.SetComp,
                     ast.GeneratorExp, ast.Import, ast.ImportFrom, ast.Delete)
        if any(isinstance(n, forbidden) for n in body_nodes):
            raise Unsupported("function includes unsupported scopes, imports, generators or comprehensions")

        positional = fn.args.posonlyargs + fn.args.args
        defaults = [inspect.Parameter.empty] * (len(positional) - len(fn.args.defaults))
        defaults.extend(_literal(node) for node in fn.args.defaults)
        params = []
        for i, (arg, default) in enumerate(zip(positional, defaults)):
            kind = (inspect.Parameter.POSITIONAL_ONLY if i < len(fn.args.posonlyargs)
                    else inspect.Parameter.POSITIONAL_OR_KEYWORD)
            params.append(inspect.Parameter(arg.arg, kind, default=default))
        for arg, node in zip(fn.args.kwonlyargs, fn.args.kw_defaults):
            default = inspect.Parameter.empty if node is None else _literal(node)
            params.append(inspect.Parameter(arg.arg, inspect.Parameter.KEYWORD_ONLY, default=default))
        if any(p.default is not inspect.Parameter.empty and not _immutable(p.default) for p in params):
            raise Unsupported("mutable default arguments are not modeled")
        bound = inspect.Signature(params).bind(*args, **kwargs)
        bound.apply_defaults()
        env = dict(bound.arguments)
        for val in env.values():
            validate_value(val)
        local = set(env)
        local.update(n.id for n in body_nodes
                     if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))

        self.depth += 1
        self.local_names.append(local)
        try:
            self.block(fn.body, env)
            return None
        except _Return as result:
            return validate_value(result.value)
        finally:
            self.local_names.pop()
            self.depth -= 1

    def name(self, name: str, env: dict[str, Any]) -> Any:
        if name in env:
            return env[name]
        if name in self.local_names[-1]:
            raise UnboundLocalError(name)
        if name in self.module.constants:
            return self.module.constants[name]
        raise Unsupported(f"name {name!r} depends on unmodeled state")

    def binary(self, op: ast.operator, a: Any, b: Any) -> Any:
        kind = type(op)
        if kind not in BINARY:
            raise Unsupported(f"operator {kind.__name__} is not modeled")
        if kind is ast.Mod and type(a) is str:
            raise Unsupported("string formatting with % is not modeled")
        if kind is ast.Mult:
            seq, count = (a, b) if type(a) in (str, list, tuple) else (b, a)
            if type(seq) in (str, list, tuple) and type(count) in (int, bool):
                cap = MAX_TEXT if type(seq) is str else MAX_ITEMS
                if len(seq) * max(0, count) > cap or abs(count) > (1 << 31):
                    raise BudgetExceeded("sequence multiplication exceeds bound")
        if kind is ast.Add and type(a) is type(b) and type(a) in (str, list, tuple):
            if len(a) + len(b) > (MAX_TEXT if type(a) is str else MAX_ITEMS):
                raise BudgetExceeded("sequence concatenation exceeds bound")
        return validate_value(BINARY[kind](a, b))

    def value(self, node: ast.AST, env: dict[str, Any]) -> Any:
        self.tick()
        self.expression_depth += 1
        try:
            if self.expression_depth > 80:
                raise BudgetExceeded("expression nesting exceeds 80")
            result = self._value(node, env)
            if type(result) is range:
                if len(result) > MAX_ITEMS:
                    raise BudgetExceeded("range exceeds 256 items")
                return result
            return validate_value(result)
        finally:
            self.expression_depth -= 1

    def _value(self, node: ast.AST, env: dict[str, Any]) -> Any:
        val = lambda n: self.value(n, env)
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return self.name(node.id, env)
        if isinstance(node, ast.List):
            return [val(x) for x in node.elts]
        if isinstance(node, ast.Tuple):
            return tuple(val(x) for x in node.elts)
        if isinstance(node, ast.Dict):
            if any(k is None for k in node.keys):
                raise Unsupported("dictionary unpacking is not modeled")
            result = {}
            for key, item in zip(node.keys, node.values):
                k = val(key)
                if type(k) is not str:
                    raise Unsupported("dictionary keys must be strings")
                result[k] = val(item)
            return result
        if isinstance(node, ast.BinOp):
            return self.binary(node.op, val(node.left), val(node.right))
        if isinstance(node, ast.UnaryOp):
            operations = {ast.Not: operator.not_, ast.UAdd: operator.pos, ast.USub: operator.neg}
            if type(node.op) not in operations:
                raise Unsupported("unsupported unary operator")
            return operations[type(node.op)](val(node.operand))
        if isinstance(node, ast.BoolOp):
            result = val(node.values[0])
            for part in node.values[1:]:
                if isinstance(node.op, ast.And) and not result:
                    break
                if isinstance(node.op, ast.Or) and result:
                    break
                result = val(part)
            return result
        if isinstance(node, ast.Compare):
            left = val(node.left)
            for op, expr in zip(node.ops, node.comparators):
                right = val(expr)
                if type(op) not in COMPARISONS:
                    raise Unsupported("comparison is not modeled")
                # Container identity and scalar interning are implementation-dependent.
                if isinstance(op, (ast.Is, ast.IsNot)) and not (
                    right is None or right is True or right is False or
                    left is None or left is True or left is False
                ):
                    raise Unsupported("identity comparisons are limited to None and booleans")
                if not COMPARISONS[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            return val(node.body if val(node.test) else node.orelse)
        if isinstance(node, ast.Subscript):
            obj = val(node.value)
            if isinstance(node.slice, ast.Slice):
                parts = [None if x is None else val(x)
                         for x in (node.slice.lower, node.slice.upper, node.slice.step)]
                return obj[slice(*parts)]
            return obj[val(node.slice)]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            name = node.func.id
            if name in env or name in self.local_names[-1]:
                raise Unsupported("calling a local variable is not modeled")
            if any(k.arg is None for k in node.keywords) or any(isinstance(a, ast.Starred) for a in node.args):
                raise Unsupported("unpacked call arguments are not modeled")
            if len({k.arg for k in node.keywords}) != len(node.keywords):
                raise Unsupported("duplicate keyword arguments")
            args = [val(a) for a in node.args]
            kwargs = {k.arg: val(k.value) for k in node.keywords}
            if name in self.module.functions:
                return self.call(name, args, kwargs)
            if name in self.module.bound or name not in BUILTINS:
                raise Unsupported(f"external or unmodeled call: {name}")
            if name == "range" and any(type(a) not in (int, bool) for a in args):
                raise Unsupported("range requires integer data")
            if name == "range" and any(abs(a) > (1 << 31) for a in args):
                raise BudgetExceeded("range endpoints exceed bound")
            if name == "round" and (len(args) > 1 or "ndigits" in kwargs):
                digits = args[1] if len(args) > 1 else kwargs["ndigits"]
                if type(digits) is not int or abs(digits) > 100:
                    raise BudgetExceeded("round precision exceeds bound")
            if name in {"min", "max"} and "key" in kwargs and kwargs["key"] is not None:
                raise Unsupported("custom key functions are not modeled")
            return BUILTINS[name](*args, **kwargs)
        raise Unsupported(f"expression {type(node).__name__} is not modeled")

    def block(self, body: list[ast.stmt], env: dict[str, Any]) -> None:
        for stmt in body:
            self.tick()
            if isinstance(stmt, ast.Return):
                raise _Return(None if stmt.value is None else self.value(stmt.value, env))
            if isinstance(stmt, ast.Pass):
                continue
            if isinstance(stmt, ast.Expr):
                self.value(stmt.value, env)
            elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                if stmt.value is None:
                    continue
                targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                value = self.value(stmt.value, env)
                for target in targets:
                    if not isinstance(target, ast.Name):
                        raise Unsupported("only simple local assignments are modeled")
                    env[target.id] = validate_value(value)
            elif isinstance(stmt, ast.AugAssign):
                if not isinstance(stmt.target, ast.Name):
                    raise Unsupported("only simple augmented assignments are modeled")
                # In-place container operations can mutate aliases; model numeric only.
                before = self.name(stmt.target.id, env)
                if type(before) in (list, dict):
                    raise Unsupported("in-place container mutation is not modeled")
                env[stmt.target.id] = self.binary(stmt.op, before, self.value(stmt.value, env))
            elif isinstance(stmt, ast.If):
                self.block(stmt.body if self.value(stmt.test, env) else stmt.orelse, env)
            elif isinstance(stmt, ast.For):
                if not isinstance(stmt.target, ast.Name):
                    raise Unsupported("loop target must be a simple name")
                items = self.value(stmt.iter, env)
                stopped = False
                for item in items:
                    self.tick()
                    env[stmt.target.id] = validate_value(item)
                    try:
                        self.block(stmt.body, env)
                    except _Continue:
                        continue
                    except _Break:
                        stopped = True
                        break
                if not stopped:
                    self.block(stmt.orelse, env)
            elif isinstance(stmt, ast.While):
                stopped = False
                while self.value(stmt.test, env):
                    self.tick()
                    try:
                        self.block(stmt.body, env)
                    except _Continue:
                        continue
                    except _Break:
                        stopped = True
                        break
                if not stopped:
                    self.block(stmt.orelse, env)
            elif isinstance(stmt, ast.Break):
                raise _Break()
            elif isinstance(stmt, ast.Continue):
                raise _Continue()
            else:
                raise Unsupported(f"statement {type(stmt).__name__} is not modeled")


def evaluate(tree: ast.Module, function: str, args: list[Any], kwargs: dict[str, Any],
             steps: int = 10000) -> Outcome:
    try:
        module = Module(tree)
        if function not in module.functions:
            return Outcome("missing", detail="top-level function not found")
        result = Interpreter(module, steps).call(function, args, kwargs)
        return Outcome("returned", tagged(result), result)
    except BudgetExceeded as exc:
        return Outcome("budget", detail=str(exc))
    except Unsupported as exc:
        return Outcome("unsupported", detail=str(exc))
    except MODELED_ERRORS as exc:
        return Outcome("raised", type(exc).__name__, detail="exception type only")
    except (_Break, _Continue):
        return Outcome("unsupported", detail="invalid loop control")
    except RecursionError:
        return Outcome("budget", detail="interpreter recursion boundary")
